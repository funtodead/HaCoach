import os
from dotenv import load_dotenv
import logging
from supabase import create_client, Client
from datetime import datetime

load_dotenv()

logger = logging.getLogger(__name__)


class SupabaseService:
    """
    Service to interact with Supabase database
    Handles all database operations including reminders
    """

    def __init__(self):
        self.url = os.getenv("SUPABASE_URL")
        self.key = os.getenv("SUPABASE_KEY")

        if not self.url or not self.key:
            logger.error("Supabase credentials not found in .env")
            raise ValueError("SUPABASE_URL and SUPABASE_KEY must be set in .env")

        self.client: Client = create_client(self.url, self.key)
        logger.info("✅ Supabase client initialized")

    # ============ USER OPERATIONS ============

    def get_or_create_user(self, wa_id: str, name: str) -> dict:
        """Get user from database or create if doesn't exist"""
        try:
            response = self.client.table("users").select("*").eq("wa_id", wa_id).execute()

            if response.data and len(response.data) > 0:
                logger.info(f"✅ User found: {wa_id}")
                return response.data[0]

            logger.info(f"👤 Creating new user: {wa_id}")
            new_user = {
                "wa_id": wa_id,
                "name": name,
                "goal": "Not specified",
                "experience_level": "beginner"
            }

            response = self.client.table("users").insert(new_user).execute()

            if response.data and len(response.data) > 0:
                logger.info(f"✅ User created: {wa_id}")
                return response.data[0]
            else:
                logger.error(f"❌ Failed to create user: {wa_id}")
                return None

        except Exception as e:
            logger.error(f"❌ Error in get_or_create_user: {str(e)}")
            return None

    def get_user_by_wa_id(self, wa_id: str) -> dict:
        """Get user by WhatsApp ID"""
        try:
            response = self.client.table("users").select("*").eq("wa_id", wa_id).execute()

            if response.data and len(response.data) > 0:
                return response.data[0]
            else:
                return None

        except Exception as e:
            logger.error(f"❌ Error getting user: {str(e)}")
            return None

    def get_user_by_id(self, user_id: int) -> dict:
        """Get user by database ID"""
        try:
            response = self.client.table("users").select("*").eq("id", user_id).execute()

            if response.data and len(response.data) > 0:
                return response.data[0]
            else:
                return None

        except Exception as e:
            logger.error(f"❌ Error getting user by ID: {str(e)}")
            return None

    def update_user_goal(self, wa_id: str, goal: str) -> bool:
        """Update user's fitness goal"""
        try:
            response = self.client.table("users").update(
                {"goal": goal, "updated_at": "now()"}
            ).eq("wa_id", wa_id).execute()

            if response.data:
                logger.info(f"✅ Updated goal for {wa_id}: {goal}")
                return True
            else:
                logger.error(f"❌ Failed to update goal for {wa_id}")
                return False

        except Exception as e:
            logger.error(f"❌ Error updating goal: {str(e)}")
            return False

    def update_user_level(self, wa_id: str, level: str) -> bool:
        """Update user's experience level"""
        try:
            response = self.client.table("users").update(
                {"experience_level": level, "updated_at": "now()"}
            ).eq("wa_id", wa_id).execute()

            if response.data:
                logger.info(f"✅ Updated level for {wa_id}: {level}")
                return True
            else:
                logger.error(f"❌ Failed to update level for {wa_id}")
                return False

        except Exception as e:
            logger.error(f"❌ Error updating level: {str(e)}")
            return False

    # ============ WORKOUT OPERATIONS ============

    def create_workout(self, user_id: int, workout_type: str, duration_minutes: int = None,
                       scheduled_date: str = None, frequency: str = "once",
                       repeat_day_of_week: int = None) -> dict:
        """Create a new workout entry with optional recurrence"""
        try:
            workout = {
                "user_id": user_id,
                "workout_type": workout_type,
                "duration_minutes": duration_minutes,
                "scheduled_date": scheduled_date,
                "completed": False,
                "frequency": frequency,
                "repeat_day_of_week": repeat_day_of_week
            }

            response = self.client.table("workouts").insert(workout).execute()

            if response.data:
                logger.info(f"✅ Workout created for user {user_id}")
                return response.data[0]
            else:
                logger.error(f"❌ Failed to create workout")
                return None

        except Exception as e:
            logger.error(f"❌ Error creating workout: {str(e)}")
            return None

    # ============ REMINDER OPERATIONS ============

    def create_reminder(self, user_id: int, reminder_text: str, scheduled_time: str,
                        frequency: str = "once", repeat_day_of_week: int = None,
                        repeat_end_date: str = None) -> dict:
        """
        Create a reminder

        Args:
            user_id: User ID
            reminder_text: What to remind about
            scheduled_time: When to send (ISO format)
            frequency: "once", "daily", "weekly"
            repeat_day_of_week: 0-6 for weekly
            repeat_end_date: When to stop repeating

        Returns:
            Reminder dict or None
        """
        try:
            reminder = {
                "user_id": user_id,
                "reminder_text": reminder_text,
                "scheduled_time": scheduled_time,
                "sent": False,
                "frequency": frequency,
                "repeat_day_of_week": repeat_day_of_week,
                "repeat_end_date": repeat_end_date
            }

            response = self.client.table("reminders").insert(reminder).execute()

            if response.data:
                logger.info(f"✅ Reminder created for user {user_id}")
                return response.data[0]
            else:
                return None

        except Exception as e:
            logger.error(f"❌ Error creating reminder: {str(e)}")
            return None

    def get_pending_reminders(self) -> list:
        from datetime import datetime
        try:
            # Use current UTC time for comparison
            now_utc = datetime.utcnow().isoformat() + "Z"
            response = self.client.table("reminders").select(
                "*"
            ).eq("sent", False).lte("scheduled_time", now_utc).execute()

            return response.data if response.data else []
        except Exception as e:
            logger.error(f"❌ Error getting pending reminders: {str(e)}")
            return []

    def mark_reminder_sent(self, reminder_id: int) -> bool:
        """
        Mark a reminder as sent

        Args:
            reminder_id: Reminder ID

        Returns:
            True if successful
        """
        try:
            response = self.client.table("reminders").update(
                {"sent": True, "sent_at": "now()"}
            ).eq("id", reminder_id).execute()

            if response.data:
                logger.info(f"✅ Reminder {reminder_id} marked as sent")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"❌ Error marking reminder sent: {str(e)}")
            return False

    def get_user_reminders(self, user_id: int) -> list:
        """Get all reminders for a user"""
        try:
            response = self.client.table("reminders").select("*").eq(
                "user_id", user_id
            ).order("scheduled_time", desc=True).execute()

            return response.data if response.data else []

        except Exception as e:
            logger.error(f"❌ Error getting user reminders: {str(e)}")
            return []


# Create a singleton instance
supabase_service = SupabaseService()