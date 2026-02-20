import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from datetime import datetime, timedelta
from app.services.supabase_service import supabase_service
import json
import requests
from flask import current_app

logger = logging.getLogger(__name__)


class ReminderScheduler:
    """
    Background scheduler that checks for pending reminders every 5 minutes
    and sends them via WhatsApp
    Handles both one-time and recurring reminders properly
    """

    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self.is_running = False

    def start(self):
        """Start the background scheduler"""
        if not self.is_running:
            try:
                # Check if job already exists
                existing_job = self.scheduler.get_job('check_reminders')
                if existing_job:
                    self.scheduler.remove_job('check_reminders')

                # Add job to check reminders every 5 minutes
                self.scheduler.add_job(
                    self.check_and_send_reminders,
                    IntervalTrigger(minutes=1),  # Check every 1 minute for accuracy
                    id='check_reminders',
                    name='Check and send pending reminders',
                    replace_existing=True
                )
                self.scheduler.start()
                self.is_running = True
                logger.info("✅ Reminder scheduler started")
            except Exception as e:
                logger.error(f"Error starting scheduler: {str(e)}")

    def stop(self):
        """Stop the background scheduler"""
        if self.is_running:
            try:
                self.scheduler.shutdown()
                self.is_running = False
                logger.info("❌ Reminder scheduler stopped")
            except Exception as e:
                logger.error(f"Error stopping scheduler: {str(e)}")

    def _send_whatsapp_message(self, wa_id: str, message: str):
        """Send a WhatsApp message via the WhatsApp API"""
        try:
            from app import create_app
            app = create_app()

            with app.app_context():
                headers = {
                    "Content-type": "application/json",
                    "Authorization": f"Bearer {current_app.config.get('ACCESS_TOKEN')}",
                }

                url = f"https://graph.facebook.com/{current_app.config.get('VERSION')}/{current_app.config.get('PHONE_NUMBER_ID')}/messages"

                data = json.dumps({
                    "messaging_product": "whatsapp",
                    "to": wa_id,
                    "type": "text",
                    "text": {"preview_url": False, "body": message}
                })

                response = requests.post(url, data=data, headers=headers, timeout=10)
                response.raise_for_status()

                logger.info(f"✅ WhatsApp message sent to {wa_id}")

        except Exception as e:
            logger.error(f"❌ Error sending WhatsApp message to {wa_id}: {str(e)}")

    def check_and_send_reminders(self):
        """
        Check for pending reminders and send them
        For recurring reminders, reschedule for next occurrence
        """
        try:
            logger.info("🔔 Checking for pending reminders...")

            # Get all pending reminders from database
            pending_reminders = supabase_service.get_pending_reminders()

            if not pending_reminders:
                logger.debug("No pending reminders to send")
                return

            logger.info(f"Found {len(pending_reminders)} pending reminders")

            # Send each reminder
            for reminder in pending_reminders:
                try:
                    reminder_id = reminder.get('id')
                    user_id = reminder.get('user_id')
                    reminder_text = reminder.get('reminder_text')
                    frequency = reminder.get('frequency', 'once')
                    repeat_day_of_week = reminder.get('repeat_day_of_week')

                    # Get user's WhatsApp ID
                    user = supabase_service.get_user_by_id(user_id)

                    if not user:
                        logger.error(f"User {user_id} not found for reminder {reminder_id}")
                        continue

                    wa_id = user.get('wa_id')
                    name = user.get('name', 'User')

                    # Format reminder message with emoji
                    message = f"🔔 *תזכורת!*\n\n{reminder_text}"

                    # Send via WhatsApp
                    self._send_whatsapp_message(wa_id, message)

                    # Handle recurring reminders
                    if frequency == "weekly" and repeat_day_of_week is not None:
                        # Create next week's reminder
                        current_time = datetime.fromisoformat(reminder.get('scheduled_time'))
                        next_reminder_time = current_time + timedelta(weeks=1)

                        supabase_service.create_reminder(
                            user_id=user_id,
                            reminder_text=reminder_text,
                            scheduled_time=next_reminder_time.isoformat(),
                            frequency="weekly",
                            repeat_day_of_week=repeat_day_of_week
                        )
                        logger.info(f"✅ Next weekly reminder scheduled for {next_reminder_time}")

                    elif frequency == "daily":
                        # Create tomorrow's reminder
                        current_time = datetime.fromisoformat(reminder.get('scheduled_time'))
                        next_reminder_time = current_time + timedelta(days=1)

                        supabase_service.create_reminder(
                            user_id=user_id,
                            reminder_text=reminder_text,
                            scheduled_time=next_reminder_time.isoformat(),
                            frequency="daily"
                        )
                        logger.info(f"✅ Next daily reminder scheduled for {next_reminder_time}")

                    # Mark original reminder as sent
                    supabase_service.mark_reminder_sent(reminder_id)

                    logger.info(f"✅ Reminder {reminder_id} sent to {name}")

                except Exception as e:
                    logger.error(f"Error sending reminder {reminder.get('id')}: {str(e)}")
                    continue

        except Exception as e:
            logger.error(f"Error in check_and_send_reminders: {str(e)}")


# Global scheduler instance
reminder_scheduler = ReminderScheduler()