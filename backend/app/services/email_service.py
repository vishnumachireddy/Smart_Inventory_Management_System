import html
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import settings


def _render_html_shell(title: str, subtitle: str, body_html: str) -> str:
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{safe_title}</title>
</head>
<body style="margin:0;padding:0;background-color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#0f172a;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:580px;background:#ffffff;border:1px solid #e2e8f0;border-radius:16px;overflow:hidden;">
          <tr>
            <td style="background:#0f172a;padding:24px 28px;border-bottom:3px solid #10b981;">
              <div style="font-size:18px;font-weight:700;color:#ffffff;letter-spacing:-0.02em;">StockSense</div>
              <div style="font-size:12px;color:#94a3b8;margin-top:4px;">{safe_subtitle}</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;font-size:14px;line-height:1.6;color:#334155;">
              <h1 style="margin:0 0 16px 0;font-size:20px;font-weight:700;color:#0f172a;">{safe_title}</h1>
              {body_html}
            </td>
          </tr>
          <tr>
            <td style="padding:18px 28px;background:#f8fafc;border-top:1px solid #e2e8f0;font-size:12px;color:#64748b;">
              StockSense Autonomous Retail Inventory Intelligence &bull; Automated Security Notification
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


class EmailService:
    @staticmethod
    def is_configured() -> bool:
        return bool(settings.SMTP_HOST.strip() and settings.SMTP_FROM_EMAIL.strip())

    @staticmethod
    def send_email(
        to_email: str,
        subject: str,
        body_text: str,
        html_body: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Attempts to deliver email via SMTP if configured.
        Never pretends an email was sent when SMTP is unconfigured,
        and never exposes secrets or tokens in delivery details.
        """
        if not EmailService.is_configured():
            return {
                "sent": False,
                "configured": False,
                "status": "FAILED",
                "recipient": to_email,
                "detail": "Email delivery is not configured (SMTP_HOST / SMTP_FROM_EMAIL unset).",
                "error_reason": "SMTP not configured",
            }

        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM_EMAIL
            msg["To"] = to_email
            msg.set_content(body_text)
            if html_body:
                msg.add_alternative(html_body, subtype="html")

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)

            return {
                "sent": True,
                "configured": True,
                "status": "SENT",
                "recipient": to_email,
                "detail": "Email delivered via SMTP.",
                "error_reason": None,
            }
        except Exception as e:
            err_label = f"SMTP delivery failed: {type(e).__name__}"
            return {
                "sent": False,
                "configured": True,
                "status": "FAILED",
                "recipient": to_email,
                "detail": err_label,
                "error_reason": err_label,
            }

    @staticmethod
    def record_delivery(
        db: Session,
        recipient_email: str,
        email_type: str,
        subject: str,
        delivery_result: Dict[str, Any],
        related_entity_type: Optional[str] = None,
        related_entity_id: Optional[str] = None,
        triggered_by_user_id: Optional[int] = None,
    ):
        from app.models.auth import EmailDeliveryLog, EmailDeliveryStatus

        now = datetime.now(timezone.utc)
        is_sent = bool(delivery_result.get("sent"))
        status_enum = EmailDeliveryStatus.SENT if is_sent else EmailDeliveryStatus.FAILED

        existing = None
        if related_entity_type and related_entity_id:
            existing = (
                db.query(EmailDeliveryLog)
                .filter(
                    EmailDeliveryLog.related_entity_type == related_entity_type,
                    EmailDeliveryLog.related_entity_id == str(related_entity_id),
                    EmailDeliveryLog.email_type == email_type,
                )
                .order_by(EmailDeliveryLog.id.desc())
                .first()
            )

        if existing and not is_sent:
            existing.attempts = (existing.attempts or 0) + 1
            existing.last_attempt_at = now
            existing.status = status_enum
            existing.error_reason = (delivery_result.get("error_reason") or delivery_result.get("detail") or "")[:480]
            existing.triggered_by_user_id = triggered_by_user_id
            db.flush()
            return existing

        log = EmailDeliveryLog(
            recipient_email=recipient_email.strip().lower(),
            email_type=email_type,
            subject=subject[:250],
            status=status_enum,
            attempts=(existing.attempts + 1) if existing else 1,
            last_attempt_at=now,
            delivered_at=now if is_sent else None,
            error_reason=None if is_sent else (delivery_result.get("error_reason") or delivery_result.get("detail") or "")[:480],
            related_entity_type=related_entity_type,
            related_entity_id=str(related_entity_id) if related_entity_id is not None else None,
            triggered_by_user_id=triggered_by_user_id,
        )
        db.add(log)
        db.flush()
        return log

    # -------------------------------------------------------------------------
    # Store Onboarding Emails (Preserved)
    # -------------------------------------------------------------------------
    @classmethod
    def send_application_confirmation(cls, to_email: str, owner_name: str, store_name: str, reference_code: str) -> Dict[str, Any]:
        subject = f"StockSense Onboarding Application Received ({reference_code})"
        body = (
            f"Hello {owner_name},\n\n"
            f"Your store onboarding application for '{store_name}' has been submitted.\n"
            f"Application Reference: {reference_code}\n"
            f"Status: PENDING\n\n"
            f"A StockSense Platform Administrator will review your business details shortly."
        )
        return cls.send_email(to_email, subject, body)

    @classmethod
    def send_info_request(cls, to_email: str, owner_name: str, store_name: str, reference_code: str, notes: str) -> Dict[str, Any]:
        subject = f"Action Required: Additional Information for {store_name} ({reference_code})"
        body = (
            f"Hello {owner_name},\n\n"
            f"Our Platform Admin team reviewed your application ({reference_code}) for '{store_name}' and requested additional information:\n\n"
            f"{notes}\n\n"
            f"Please reply with the requested verification details."
        )
        return cls.send_email(to_email, subject, body)

    @classmethod
    def send_activation_invitation(cls, to_email: str, full_name: str, store_name: str, role_label: str, activation_url: str) -> Dict[str, Any]:
        subject = f"Activate Your StockSense {role_label} Account — {store_name}"
        body = (
            f"Hello {full_name},\n\n"
            f"Your {role_label} account for '{store_name}' is ready for activation.\n"
            f"Set your password using this single-use activation link (expires in 48 hours):\n"
            f"{activation_url}\n\n"
            f"Do not share this link with anyone."
        )
        html_body = _render_html_shell(
            f"Activate Your {role_label} Account",
            f"Account Provisioned • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Your <strong>{html.escape(role_label)}</strong> account for <strong>{html.escape(store_name)}</strong> has been provisioned and is ready for activation.</p>
            <p style="margin:24px 0;">
              <a href="{html.escape(activation_url)}" style="display:inline-block;background:#10b981;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:8px;">
                Set Password &amp; Activate Account
              </a>
            </p>
            <p style="font-size:12px;color:#64748b;">This single-use link expires in 48 hours. Never share this link with anyone.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_rejection_notice(cls, to_email: str, owner_name: str, store_name: str, reference_code: str, reason: str) -> Dict[str, Any]:
        subject = f"StockSense Application Update ({reference_code})"
        body = (
            f"Hello {owner_name},\n\n"
            f"Your store onboarding application ({reference_code}) for '{store_name}' was not approved.\n"
            f"Reason: {reason}\n"
        )
        return cls.send_email(to_email, subject, body)

    # -------------------------------------------------------------------------
    # Legacy Staff Registration Templates (Preserved)
    # -------------------------------------------------------------------------
    @classmethod
    def send_staff_verification_email(
        cls,
        to_email: str,
        full_name: str,
        store_name: str,
        otp_code: str,
        verification_url: str,
        expiry_minutes: int = 15,
    ) -> Dict[str, Any]:
        subject = "Verify your StockSense Staff Registration"
        body = (
            f"Hello {full_name},\n\n"
            f"Verification OTP: {otp_code}\n\n"
            f"Or open: {verification_url}\n\nExpires in {expiry_minutes} minutes."
        )
        html_body = _render_html_shell(
            "Verify Your Email Address",
            f"Staff Registration Verification • {store_name}",
            f"<p>Hello <strong>{html.escape(full_name)}</strong>,</p><p>OTP: <strong>{html.escape(otp_code)}</strong></p><p><a href=\"{html.escape(verification_url)}\">Verify Email</a></p>",
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_staff_manager_result_email(
        cls,
        to_email: str,
        full_name: str,
        store_name: str,
        reference_code: str,
        outcome: str,
        reason: Optional[str] = None,
        status_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        subject = f"Staff Registration Update — {store_name} ({reference_code})"
        body = f"Hello {full_name},\n\nStatus: {outcome}\nReason: {reason or '-'}\n{status_url or ''}"
        return cls.send_email(to_email, subject, body)

    @classmethod
    def send_staff_approval_invitation_email(
        cls,
        to_email: str,
        full_name: str,
        store_name: str,
        store_code: str,
        reference_code: str,
        activation_url: str,
        expiry_hours: int = 48,
        is_reminder: bool = False,
    ) -> Dict[str, Any]:
        return cls.send_vacancy_accepted_invitation_email(
            to_email=to_email,
            full_name=full_name,
            job_title="Store Staff",
            employment_type="Full-time",
            working_hours=None,
            store_name=store_name,
            store_code=store_code,
            reference_code=reference_code,
            activation_url=activation_url,
            expiry_hours=expiry_hours,
            is_reminder=is_reminder,
        )

    @classmethod
    def send_staff_rejection_email(
        cls,
        to_email: str,
        full_name: str,
        store_name: str,
        reference_code: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        return cls.send_vacancy_rejected_email(
            to_email=to_email,
            full_name=full_name,
            job_title="Store Staff",
            store_name=store_name,
            reference_code=reference_code,
            reason=reason,
        )

    @classmethod
    def send_staff_status_recovery_email(
        cls,
        to_email: str,
        full_name: str,
        reference_code: str,
        store_name: str,
        status_url: str,
    ) -> Dict[str, Any]:
        return cls.send_vacancy_status_recovery_email(
            to_email=to_email,
            full_name=full_name,
            reference_code=reference_code,
            job_title="Store Staff",
            store_name=store_name,
            status_url=status_url,
        )

    # -------------------------------------------------------------------------
    # Store Vacancy & Recruitment Lifecycle Emails
    # -------------------------------------------------------------------------
    @classmethod
    def send_vacancy_application_verification_email(
        cls,
        to_email: str,
        full_name: str,
        job_title: str,
        store_name: str,
        reference_code: str,
        otp_code: str,
        verification_url: str,
        expiry_minutes: int = 15,
    ) -> Dict[str, Any]:
        subject = f"Verify your StockSense Job Application — {job_title}"
        body = (
            f"Hello {full_name},\n\n"
            f"Your application ({reference_code}) for '{job_title}' at '{store_name}' has been received.\n"
            f"Before your application enters the Store Manager's review queue, please verify your email using this OTP:\n\n"
            f"Verification OTP: {otp_code}\n\n"
            f"Or verify directly via link:\n{verification_url}\n\n"
            f"Expires in {expiry_minutes} minutes. Never share this code with anyone."
        )
        html_body = _render_html_shell(
            "Verify Your Job Application Email",
            f"{job_title} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Thank you for applying for <strong>{html.escape(job_title)}</strong> at <strong>{html.escape(store_name)}</strong> (Ref: <code>{html.escape(reference_code)}</code>).</p>
            <p>Verify your email address so the Store Manager can review your application:</p>
            <div style="margin:20px 0;padding:18px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:12px;text-align:center;">
              <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.1em;color:#64748b;margin-bottom:6px;">One-Time Verification Code</div>
              <div style="font-size:28px;font-weight:700;letter-spacing:0.25em;color:#0f172a;font-family:monospace;">{html.escape(otp_code)}</div>
            </div>
            <p style="margin:20px 0;">
              <a href="{html.escape(verification_url)}" style="display:inline-block;background:#0f172a;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:8px;">
                Verify Email Automatically
              </a>
            </p>
            <p style="font-size:12px;color:#64748b;">Expires in <strong>{expiry_minutes} minutes</strong>. Never share this OTP.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_vacancy_email_verified_notice(
        cls,
        to_email: str,
        full_name: str,
        job_title: str,
        store_name: str,
        reference_code: str,
        status_url: str,
    ) -> Dict[str, Any]:
        subject = f"Application Verified & Sent to Store Manager — {job_title}"
        body = (
            f"Hello {full_name},\n\n"
            f"Your email is verified for application {reference_code} ({job_title} at {store_name}).\n"
            f"Your application is now in the Store Manager review queue.\n"
            f"Track your status: {status_url}\n"
        )
        html_body = _render_html_shell(
            "Application Sent for Manager Review",
            f"{job_title} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Your email has been verified. Application <code>{html.escape(reference_code)}</code> for <strong>{html.escape(job_title)}</strong> at <strong>{html.escape(store_name)}</strong> has been delivered to the Store Manager.</p>
            <p style="margin:20px 0;">
              <a href="{html.escape(status_url)}" style="display:inline-block;background:#0f172a;color:#ffffff;text-decoration:none;font-weight:600;padding:10px 18px;border-radius:8px;">
                View Application Timeline
              </a>
            </p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_vacancy_shortlisted_email(
        cls,
        to_email: str,
        full_name: str,
        job_title: str,
        store_name: str,
        reference_code: str,
        status_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        subject = f"You Were Shortlisted — {job_title} ({store_name})"
        body = (
            f"Hello {full_name},\n\n"
            f"Good news! The Store Manager at '{store_name}' has shortlisted your application ({reference_code}) for '{job_title}'.\n"
            f"We will notify you once final hiring selection is complete.\n"
        )
        if status_url:
            body += f"\nView status: {status_url}\n"
        html_body = _render_html_shell(
            "Application Shortlisted",
            f"{job_title} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Your application (<code>{html.escape(reference_code)}</code>) for <strong>{html.escape(job_title)}</strong> at <strong>{html.escape(store_name)}</strong> has been moved to <strong>SHORTLISTED</strong>.</p>
            <p>You will receive a follow-up update once final selection is made.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_vacancy_accepted_invitation_email(
        cls,
        to_email: str,
        full_name: str,
        job_title: str,
        employment_type: str,
        working_hours: Optional[str],
        store_name: str,
        store_code: str,
        reference_code: str,
        activation_url: str,
        expiry_hours: int = 48,
        is_reminder: bool = False,
    ) -> Dict[str, Any]:
        subject = (
            f"Reminder: Activate Your StockSense Account — {job_title} ({store_name})"
            if is_reminder
            else f"Welcome to StockSense — Activate Your {job_title} Account"
        )
        hours_line = f"Working Hours: {working_hours}\n" if working_hours else ""
        intro = (
            f"Here is your fresh single-use activation link for '{job_title}' at '{store_name}' ({store_code}). Prior activation links have been invalidated."
            if is_reminder
            else f"Welcome to StockSense! Your application ({reference_code}) for '{job_title}' at '{store_name}' ({store_code}) has been ACCEPTED."
        )
        body = (
            f"Hello {full_name},\n\n"
            f"{intro}\n\n"
            f"Approved Role: {job_title} ({employment_type})\n"
            f"Assigned Store: {store_name} ({store_code})\n"
            f"{hours_line}"
            f"\nCreate your own password using this single-use activation link (expires in {expiry_hours} hours):\n"
            f"{activation_url}\n\n"
            f"Security Notice: Never share this link with anyone."
        )
        hours_html = (
            f"<br/><strong>Working Hours:</strong> {html.escape(working_hours)}"
            if working_hours
            else ""
        )
        html_body = _render_html_shell(
            "Reminder: Activate Your Staff Account" if is_reminder else "Welcome to StockSense!",
            f"{job_title} • {store_name} ({store_code})",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>{html.escape(intro)}</p>
            <div style="margin:16px 0;padding:14px;background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;color:#065f46;">
              <strong>Position:</strong> {html.escape(job_title)} ({html.escape(employment_type)})<br/>
              <strong>Assigned Store:</strong> {html.escape(store_name)} ({html.escape(store_code)})
              {hours_html}
            </div>
            <p style="margin:22px 0;">
              <a href="{html.escape(activation_url)}" style="display:inline-block;background:#10b981;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:8px;">
                Set Password &amp; Activate Staff Account
              </a>
            </p>
            <p style="font-size:12px;color:#64748b;">This single-use link expires in {expiry_hours} hours. Never share your activation link.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_vacancy_rejected_email(
        cls,
        to_email: str,
        full_name: str,
        job_title: str,
        store_name: str,
        reference_code: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        subject = f"StockSense Application Update — {job_title} ({reference_code})"
        reason_text = reason.strip() if reason and reason.strip() else "Another candidate was selected for this opening."
        body = (
            f"Hello {full_name},\n\n"
            f"Thank you for applying for '{job_title}' at '{store_name}' (Reference: {reference_code}).\n"
            f"Status: REJECTED\n"
            f"Reason: {reason_text}\n\n"
            f"You are welcome to apply to other published vacancies on StockSense."
        )
        html_body = _render_html_shell(
            "Application Status Update",
            f"{job_title} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Thank you for your interest in <strong>{html.escape(job_title)}</strong> at <strong>{html.escape(store_name)}</strong> (<code>{html.escape(reference_code)}</code>).</p>
            <div style="margin:16px 0;padding:14px;background:#fff1f2;border:1px solid #fecdd3;border-radius:10px;color:#9f1239;">
              <strong>Outcome:</strong> Not selected<br/>
              <strong>Reason:</strong> {html.escape(reason_text)}
            </div>
            <p style="font-size:13px;color:#475569;">Please check our open vacancies page for future openings across StockSense stores.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_vacancy_status_recovery_email(
        cls,
        to_email: str,
        full_name: str,
        reference_code: str,
        job_title: str,
        store_name: str,
        status_url: str,
    ) -> Dict[str, Any]:
        subject = f"StockSense Application Status Link ({reference_code})"
        body = (
            f"Hello {full_name},\n\n"
            f"Use this private link to view the current status of your application ({reference_code}) for '{job_title}' at '{store_name}':\n"
            f"{status_url}\n\n"
            f"If you did not request this link, please ignore this email."
        )
        html_body = _render_html_shell(
            "Your Private Application Status Link",
            f"{job_title} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Open the secure link below to check the live progress of your application (<code>{html.escape(reference_code)}</code>) for <strong>{html.escape(job_title)}</strong> at <strong>{html.escape(store_name)}</strong>.</p>
            <p style="margin:22px 0;">
              <a href="{html.escape(status_url)}" style="display:inline-block;background:#0f172a;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:8px;">
                View Application Timeline
              </a>
            </p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)

    @classmethod
    def send_account_activated_confirmation_email(
        cls,
        to_email: str,
        full_name: str,
        store_name: str,
        role_label: str,
    ) -> Dict[str, Any]:
        subject = f"StockSense Account Activated — {store_name}"
        body = (
            f"Hello {full_name},\n\n"
            f"Your StockSense {role_label} account for '{store_name}' is now active.\n"
            f"You can sign in anytime using the StockSense Staff Portal.\n"
        )
        html_body = _render_html_shell(
            "Account Successfully Activated",
            f"{role_label} • {store_name}",
            f"""
            <p>Hello <strong>{html.escape(full_name)}</strong>,</p>
            <p>Your <strong>{html.escape(role_label)}</strong> account for <strong>{html.escape(store_name)}</strong> is now active. You may sign in with your password.</p>
            """,
        )
        return cls.send_email(to_email, subject, body, html_body=html_body)
