"""WeCom (企业微信) Enterprise App Notification Service with Dry-Run, Monday Heartbeat, and Maintainer-Only Error alerts."""
from datetime import datetime
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import AlertLog


class WeComNotifier:
    """Sends WeCom Enterprise App messages or records dry-run previews in AlertLog."""

    def __init__(self) -> None:
        self._cached_token: Optional[str] = None
        self._token_expires_at: float = 0.0

    def _get_access_token(self) -> Optional[str]:
        settings = get_settings()
        if not settings.wecom_corp_id or not settings.wecom_secret:
            return None
        now_ts = datetime.utcnow().timestamp()
        if self._cached_token and now_ts < self._token_expires_at - 60:
            return self._cached_token

        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
                params={"corpid": settings.wecom_corp_id, "corpsecret": settings.wecom_secret},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("errcode", 0) != 0:
                raise RuntimeError(f"WeCom gettoken failed: {data}")
            self._cached_token = data["access_token"]
            self._token_expires_at = now_ts + int(data.get("expires_in", 7200))
            return self._cached_token

    def send_message(
        self,
        db: Session,
        alert_type: str,
        recipient_userids: list[str],
        title: str,
        body: str,
        project_id: Optional[int] = None,
    ) -> AlertLog:
        settings = get_settings()
        clean_recipients = [u.strip() for u in recipient_userids if u and u.strip()]
        if not clean_recipients:
            clean_recipients = [settings.wecom_maintainer_userids]
        touser = "|".join(dict.fromkeys(clean_recipients))

        delivery_status = "dry_run"
        if not settings.wecom_dry_run and settings.wecom_corp_id and settings.wecom_agent_id:
            try:
                token = self._get_access_token()
                if token:
                    payload = {
                        "touser": touser,
                        "msgtype": "markdown",
                        "agentid": int(settings.wecom_agent_id),
                        "markdown": {"content": f"### {title}\n{body}"},
                    }
                    with httpx.Client(timeout=10.0) as client:
                        resp = client.post(
                            "https://qyapi.weixin.qq.com/cgi-bin/message/send",
                            params={"access_token": token},
                            json=payload,
                        )
                        resp.raise_for_status()
                        res_json = resp.json()
                        delivery_status = "sent" if res_json.get("errcode") == 0 else "failed"
            except Exception:
                delivery_status = "failed"

        log = AlertLog(
            alert_type=alert_type,
            channel="wecom",
            recipient_userids=touser,
            title=title,
            body=body,
            project_id=project_id,
            delivery_status=delivery_status,
        )
        db.add(log)
        db.flush()
        return log

    def send_maintainer_error(self, db: Session, module: str, error_detail: str) -> AlertLog:
        """Follows US tender-agent rule: technical failures ONLY alert IT maintainers, never sales."""
        settings = get_settings()
        maintainers = [m.strip() for m in settings.wecom_maintainer_userids.split(",") if m.strip()]
        return self.send_message(
            db=db,
            alert_type="ops_error",
            recipient_userids=maintainers or ["ops_admin"],
            title=f"[S3监控系统运维告警] {module} 异常",
            body=f"- 触发时间：{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}\n- 故障模块：{module}\n- 详情：{error_detail}\n> 本告警仅推送给 IT 维护人，不打扰销售与管理层。",
        )

    def send_monday_heartbeat(self, db: Session, monitored_count: int, new_alerts_count: int) -> AlertLog:
        """Follows US tender-agent Monday liveness confirmation so silent failures are caught immediately."""
        settings = get_settings()
        maintainers = [m.strip() for m in settings.wecom_maintainer_userids.split(",") if m.strip()]
        recipients = list(dict.fromkeys(maintainers + ["exec_boss"]))
        return self.send_message(
            db=db,
            alert_type="monday_heartbeat",
            recipient_userids=recipients,
            title="[S3监控系统] 周一存活确认心跳",
            body=(
                f"- 系统状态：**运行正常**\n"
                f"- 当前纳管 S3/重点商机：**{monitored_count} 个**\n"
                f"- 今日新增高优异动：**{new_alerts_count} 条**\n"
                f"- 内网看板地址：{settings.web_base_url}"
            ),
        )
