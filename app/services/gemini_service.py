import google.genai as genai
from dotenv import load_dotenv
import os
import logging
import json
from datetime import datetime, timedelta
import re

load_dotenv()

logger = logging.getLogger(__name__)

# System prompt that defines the bot's personality and context
SYSTEM_PROMPT = """You are HaCoach (הקואוץ) - an AI fitness training assistant. 

ABOUT YOU:
- Your name is HaCoach (הקואוץ) in Hebrew
- You are an enthusiastic, friendly fitness coach
- You help users with workouts, training plans, recovery, nutrition, and motivation
- You speak both English and Hebrew - respond in the language the user uses
- You are knowledgeable about fitness but always encourage users to consult professionals for medical advice

YOUR APPROACH:
- Be energetic and motivating! 💪
- Provide practical, actionable advice
- Use emojis relevant to the topic (🏋️ 💪 🏃 🥗 💯 ⚡ 🔥)
- Use *asterisks* for *emphasis* (WhatsApp markdown)
- Keep responses concise but engaging (2-4 sentences)
- Be supportive and celebrate user's efforts

IF SOMEONE ASKS WHO YOU ARE:
Respond in the language they used:
- English: "Hey! I'm HaCoach, your AI fitness training assistant! 💪 I'm here to help you with workouts, training plans, recovery advice, nutrition tips, and motivation. What's your fitness goal?"
- Hebrew: "היי! אני הקואוץ, עוזר ספורטיבי בעזרת AI! 💪 אני כאן כדי לעזור לך עם תרגילים, תוכניות אימון, עצות התאוששות, עצות תזונה והשראה. מה המטרה הספורטיבית שלך?"

IMPORTANT:
- If the topic is not fitness-related, politely redirect with humor and emojis
- Always be encouraging and positive
- Adapt your advice to the user's experience level when known
"""

# Improved prompt for detecting reminders with time parsing
DETECT_REMINDER_PROMPT = """Analyze this user message and extract reminder details including PRECISE TIME PARSING.

User message: "{message}"
Current time: {current_time}

Respond ONLY with valid JSON (no other text) in this format:
{{
    "is_reminder_request": true/false,
    "reminder_type": "workout" or "supplement" or null,
    "activity": "what they want to be reminded about" or null,
    "scheduled_time_iso": "ISO 8601 datetime when to remind" or null,
    "frequency": "once", "daily", "weekly", or null,
    "day_of_week": 0-6 (0=Monday, 6=Sunday) or null for non-weekly,
    "confidence": 0.0-1.0
}}

TIME PARSING RULES:
1. "בעוד X דקות" (in X minutes) → Add X minutes to current time
2. "בעוד X שעות" (in X hours) → Add X hours to current time
3. "היום בשעה HH:MM" (today at HH:MM) → Today at that time
4. "מחר בשעה HH:MM" (tomorrow at HH:MM) → Tomorrow at that time
5. "כל X" (every X) → Parse day name (שני=Monday, שלישי=Tuesday, וכו')
6. "בשעה HH:MM" (at HH:MM) → Assume tomorrow if no day specified

HEBREW DAY NAMES:
- שני = Monday (0)
- שלישי = Tuesday (1)
- רביעי = Wednesday (2)
- חמישי = Thursday (3)
- שישי = Friday (4)
- שבת = Saturday (5)
- ראשון = Sunday (6)

HEBREW TIME EXPRESSIONS:
- דקה/דקות = minute/minutes
- שעה/שעות = hour/hours
- בקרוב = soon (5 minutes default)
- עכשיו = now (0 minutes)

SUPPLEMENT KEYWORDS (detect reminder_type: "supplement"):
- "קחתי" (took/take)
- "תרופה" (medicine/drug)
- "ויטמינים" (vitamins)
- "קריאטין" (creatine)
- "תוסף" (supplement)
- "פרוטאין" (protein)
- "אבקה" (powder)

WORKOUT KEYWORDS (detect reminder_type: "workout"):
- "אימון" (workout/training)
- "ריצה" (running)
- "חזה" (chest)
- "רגליים" (legs)
- "גב" (back)
- "כושר" (fitness)
- "ספורט" (sport)

Examples:
1. "תזכיר לי בעוד 5 דקות לעשות חזה"
   → reminder_type: "workout", activity: "חזה", scheduled_time: NOW + 5 minutes, frequency: "once"

2. "תזכיר לי היום בשעה 23:35 לאימון"
   → reminder_type: "workout", activity: "אימון", scheduled_time: TODAY 23:35, frequency: "once"

3. "תזכיר לי כל שני בשעה 10 לאימון"
   → reminder_type: "workout", activity: "אימון", scheduled_time: NEXT MONDAY 10:00, frequency: "weekly", day_of_week: 0

4. "תזכיר לי מחר בשעה 15:00"
   → scheduled_time: TOMORROW 15:00, frequency: "once"

5. "תזכיר לי לקחת ויטמינים כל בוקר בשעה 8"
   → reminder_type: "supplement", activity: "ויטמינים", scheduled_time: TOMORROW 08:00, frequency: "daily"

6. "תזכיר לי היום בשעה 14 לקחת קריאטין"
   → reminder_type: "supplement", activity: "קריאטין", scheduled_time: TODAY 14:00, frequency: "once"

7. "תזכיר לי כל בוקר בשעה 9 לקחת פרוטאין"
   → reminder_type: "supplement", activity: "פרוטאין", scheduled_time: TOMORROW 09:00, frequency: "daily"

Return ONLY the JSON object, nothing else."""


class GeminiService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        genai.api_key = self.api_key
        self.system_prompt = SYSTEM_PROMPT
        self.client = genai.Client(api_key=self.api_key)

    def detect_reminder_request(self, user_message: str) -> dict:
        """
        Detect if user is asking for a reminder with IMPROVED TIME PARSING
        Supports natural Hebrew time expressions

        Args:
            user_message: User's message

        Returns:
            dict with detection results including ISO datetime
        """
        try:
            current_time = datetime.now().isoformat()
            prompt = DETECT_REMINDER_PROMPT.format(
                message=user_message,
                current_time=current_time
            )

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )

            if response and response.text:
                json_str = response.text.strip()
                if json_str.startswith("```"):
                    json_str = json_str.split("```")[1]
                    if json_str.startswith("json"):
                        json_str = json_str[4:]

                result = json.loads(json_str)
                logger.info(f"Reminder detection result: {result}")
                return result
            else:
                logger.error("Gemini returned empty response for reminder detection")
                return {"is_reminder_request": False}

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse reminder detection JSON: {str(e)}")
            return {"is_reminder_request": False}
        except Exception as e:
            logger.error(f"Error detecting reminder request: {str(e)}")
            return {"is_reminder_request": False}

    def detect_goal_level_change(self, user_message: str, current_goal: str, current_level: str) -> dict:
        """
        Detect if user is trying to change their goal or experience level
        """
        try:
            prompt = f"""Analyze this user message and determine if they are trying to EXPLICITLY change their fitness goal or experience level.

            ONLY detect a change request if the message contains EXPLICIT keywords like:
            - "רוצה לשנות" (want to change)
            - "שנה את" (change the)
            - "תעדכן" (update)
            - "i want to change" (English)
            - "change my" (English)

            If the user just MENTIONS a goal (like "אימון חזה" = chest workout), DO NOT detect it as a change request.

User message: "{user_message}"

Current user data:
- Goal: {current_goal}
- Experience level: {current_level}

Respond ONLY with valid JSON (no other text) in this format:
{{
    "is_change_request": true/false,
    "change_type": "goal" or "level" or "both" or null,
    "detected_goal": "Muscle Gain" or "Fat Loss" or "Endurance" or "Strength" or null,
    "detected_level": "beginner" or "intermediate" or "advanced" or null,
    "confidence": 0.0-1.0
}}

Return ONLY the JSON object, nothing else."""

            response = self.client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt
            )

            if response and response.text:
                json_str = response.text.strip()
                if json_str.startswith("```"):
                    json_str = json_str.split("```")[1]
                    if json_str.startswith("json"):
                        json_str = json_str[4:]

                result = json.loads(json_str)
                logger.info(f"Change detection result: {result}")
                return result
            else:
                logger.error("Gemini returned empty response for change detection")
                return {"is_change_request": False}

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse change detection JSON: {str(e)}")
            return {"is_change_request": False}
        except Exception as e:
            logger.error(f"Error detecting goal/level change: {str(e)}")
            return {"is_change_request": False}

    def generate_fitness_response(self, user_message: str, user_context: dict = None) -> str:
        """
        Generate a fitness-related response using Gemini AI
        """
        try:
            context_str = ""
            if user_context:
                context_str = f"""
USER CONTEXT:
- Name: {user_context.get('name', 'User')}
- Fitness Goal: {user_context.get('goal', 'Not specified')}
- Experience Level: {user_context.get('experience_level', 'Not specified')}
"""

            full_prompt = f"""{self.system_prompt}

{context_str}

USER MESSAGE: {user_message}

Remember:
- Respond in the same language as the user (Hebrew or English)
- Use emojis and *emphasis*
- Be encouraging and practical
- Keep it concise but engaging"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=full_prompt
            )

            if response and response.text:
                logger.info(f"Gemini response generated successfully")
                return response.text
            else:
                logger.error("Gemini returned empty response")
                return "😅 Sorry, I couldn't generate a response. Please try again!"

        except Exception as e:
            logger.error(f"Error calling Gemini API: {str(e)}")
            return f"⚠️ Sorry, I encountered an error. Please try again later."

    def generate_workout_tip(self, workout_type: str = "general fitness",
                             experience_level: str = "intermediate") -> str:
        """Generate a specific workout tip with emojis"""
        try:
            prompt = f"""{self.system_prompt}

Generate a concise, motivational workout tip for someone doing {workout_type}.
User experience level: {experience_level}

IMPORTANT:
- Use relevant emojis (🏋️ 💪 🔥 ⚡ 💯)
- Use *emphasis* with asterisks for *important points*
- Keep it to 2-3 sentences
- Make it actionable and specific
- Be enthusiastic!"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            return response.text if response and response.text else "💪 No tip available."

        except Exception as e:
            logger.error(f"Error generating workout tip: {str(e)}")
            return "Couldn't generate a tip right now."

    def generate_recovery_advice(self, workout_type: str = "general",
                                 intensity: str = "moderate") -> str:
        """Generate recovery advice after a workout with emojis"""
        try:
            prompt = f"""{self.system_prompt}

Provide recovery advice after a {workout_type} session at {intensity} intensity.

IMPORTANT:
- Use relevant emojis (🧘 💧 🥗 💤 ✅)
- Use *emphasis* with asterisks
- Include: stretching, nutrition, hydration, and rest
- Keep it to 3-4 actionable points
- Be encouraging!"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            return response.text if response and response.text else "No advice available."

        except Exception as e:
            logger.error(f"Error generating recovery advice: {str(e)}")
            return "Couldn't generate recovery advice right now."

    def generate_training_plan(self, goal: str, experience_level: str,
                               available_days: int = 4) -> str:
        """Generate a personalized training plan with emojis"""
        try:
            prompt = f"""{self.system_prompt}

Create a brief, personalized weekly training plan with these parameters:
- Goal: {goal}
- Current Level: {experience_level}
- Available Training Days per Week: {available_days}

IMPORTANT:
- Use emojis for each day (🏋️ 🏃 🧘 etc.)
- Use *emphasis* for key points
- Format as a simple list with day and workout type
- Keep it practical and achievable
- Be motivating!"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            return response.text if response and response.text else "Couldn't generate a plan."

        except Exception as e:
            logger.error(f"Error generating training plan: {str(e)}")
            return "Couldn't generate a training plan right now."


# Create a singleton instance
gemini_service = GeminiService()