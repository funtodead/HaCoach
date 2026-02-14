import os
from dotenv import load_dotenv
import logging
from supabase import create_client, Client

load_dotenv()

logger = logging.getLogger(__name__)


class SupabaseService:
    """
    Service to interact with Supabase database
    Handles all database operations for users, workouts, supplements, and reminders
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
        """
        Get user from database or create if doesn't exist

        Args:
            wa_id: WhatsApp user ID (phone number)
            name: User's name

        Returns:
            User dict with id, goal, experience_level, etc.
        """
        try:
            # Try to get existing user
            response = self.client.table("users").select("*").eq("wa_id", wa_id).execute()

            if response.data and len(response.data) > 0:
                logger.info(f"✅ User found: {wa_id}")
                return response.data[0]

            # User doesn't exist, create new one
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

    def update_user_goal(self, wa_id: str, goal: str) -> bool:
        """
        Update user's fitness goal

        Args:
            wa_id: WhatsApp user ID
            goal: Fitness goal (e.g., "Muscle Gain", "Fat Loss")

        Returns:
            True if successful, False otherwise
        """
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
        """
        Update user's experience level

        Args:
            wa_id: WhatsApp user ID
            level: Experience level (beginner, intermediate, advanced)

        Returns:
            True if successful, False otherwise
        """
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

    def get_user_by_wa_id(self, wa_id: str) -> dict:
        """
        Get user by WhatsApp ID

        Args:
            wa_id: WhatsApp user ID

        Returns:
            User dict or None
        """
        try:
            response = self.client.table("users").select("*").eq("wa_id", wa_id).execute()

            if response.data and len(response.data) > 0:
                return response.data[0]
            else:
                return None

        except Exception as e:
            logger.error(f"❌ Error getting user: {str(e)}")
            return None

    # ============ WORKOUT OPERATIONS ============

    def create_workout(self, user_id: int, workout_type: str, duration_minutes: int,
                       scheduled_date: str) -> dict:
        """
        Create a new workout entry

        Args:
            user_id: User ID from database
            workout_type: Type of workout (e.g., "Chest Day", "Running")
            duration_minutes: Duration in minutes
            scheduled_date: When the workout is scheduled (ISO format)

        Returns:
            Workout dict or None
        """
        try:
            workout = {
                "user_id": user_id,
                "workout_type": workout_type,
                "duration_minutes": duration_minutes,
                "scheduled_date": scheduled_date,
                "completed": False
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

    def get_user_workouts(self, user_id: int, limit: int = 10) -> list:
        """
        Get user's workouts

        Args:
            user_id: User ID
            limit: Max number of workouts to return

        Returns:
            List of workouts
        """
        try:
            response = self.client.table("workouts").select("*").eq(
                "user_id", user_id
            ).order("scheduled_date", desc=True).limit(limit).execute()

            return response.data if response.data else []

        except Exception as e:
            logger.error(f"❌ Error getting workouts: {str(e)}")
            return []

    def mark_workout_complete(self, workout_id: int) -> bool:
        """
        Mark a workout as completed

        Args:
            workout_id: Workout ID

        Returns:
            True if successful
        """
        try:
            response = self.client.table("workouts").update(
                {"completed": True, "updated_at": "now()"}
            ).eq("id", workout_id).execute()

            if response.data:
                logger.info(f"✅ Workout {workout_id} marked complete")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"❌ Error marking workout complete: {str(e)}")
            return False

    # ============ SUPPLEMENT OPERATIONS ============

    def add_supplement(self, user_id: int, name: str, dosage: str,
                       frequency: str, reminder_time: str) -> dict:
        """
        Add a supplement for user

        Args:
            user_id: User ID
            name: Supplement name (e.g., "Creatine")
            dosage: Dosage (e.g., "5g")
            frequency: Frequency (e.g., "daily")
            reminder_time: Time to remind (e.g., "08:00")

        Returns:
            Supplement dict or None
        """
        try:
            supplement = {
                "user_id": user_id,
                "name": name,
                "dosage": dosage,
                "frequency": frequency,
                "reminder_time": reminder_time,
                "is_active": True
            }

            response = self.client.table("supplements").insert(supplement).execute()

            if response.data:
                logger.info(f"✅ Supplement added for user {user_id}: {name}")
                return response.data[0]
            else:
                return None

        except Exception as e:
            logger.error(f"❌ Error adding supplement: {str(e)}")
            return None

    def get_user_supplements(self, user_id: int) -> list:
        """
        Get all active supplements for user

        Args:
            user_id: User ID

        Returns:
            List of supplements
        """
        try:
            response = self.client.table("supplements").select("*").eq(
                "user_id", user_id
            ).eq("is_active", True).execute()

            return response.data if response.data else []

        except Exception as e:
            logger.error(f"❌ Error getting supplements: {str(e)}")
            return []

    def remove_supplement(self, supplement_id: int) -> bool:
        """
        Remove/deactivate a supplement

        Args:
            supplement_id: Supplement ID

        Returns:
            True if successful
        """
        try:
            response = self.client.table("supplements").update(
                {"is_active": False}
            ).eq("id", supplement_id).execute()

            if response.data:
                logger.info(f"✅ Supplement {supplement_id} removed")
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"❌ Error removing supplement: {str(e)}")
            return False

    # ============ REMINDER OPERATIONS ============

    def create_reminder(self, user_id: int, reminder_text: str, reminder_type: str,
                        scheduled_time: str) -> dict:
        """
        Create a custom reminder

        Args:
            user_id: User ID
            reminder_text: What to remind about (e.g., "Do chest workout")
            reminder_type: Type (custom, workout, supplement, tip)
            scheduled_time: When to send (ISO format with timezone)

        Returns:
            Reminder dict or None
        """
        try:
            reminder = {
                "user_id": user_id,
                "reminder_text": reminder_text,
                "reminder_type": reminder_type,
                "scheduled_time": scheduled_time,
                "sent": False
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
        """
        Get all reminders that should be sent (not yet sent, time has passed)

        Returns:
            List of pending reminders
        """
        try:
            response = self.client.table("reminders").select(
                "*"
            ).eq("sent", False).lte("scheduled_time", "now()").execute()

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


# Create a singleton instance
supabase_service = SupabaseService()