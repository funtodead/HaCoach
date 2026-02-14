import google.genai as genai
from dotenv import load_dotenv
import os
import logging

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

class GeminiService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        # Initialize google.genai with API key
        genai.api_key = self.api_key
        self.system_prompt = SYSTEM_PROMPT
        # Create a client for the new API
        self.client = genai.Client(api_key=self.api_key)

    def generate_fitness_response(self, user_message: str, user_context: dict = None) -> str:
        """
        Generate a fitness-related response using Gemini AI with emojis, markdown, and personality

        Args:
            user_message: The message from the user
            user_context: Optional context about the user (name, goal, experience_level, etc.)

        Returns:
            AI-generated response with emojis and formatting
        """
        try:
            # Build user context string
            context_str = ""
            if user_context:
                context_str = f"""
USER CONTEXT:
- Name: {user_context.get('name', 'User')}
- Fitness Goal: {user_context.get('goal', 'Not specified')}
- Experience Level: {user_context.get('experience_level', 'Not specified')}
"""

            # Build the full prompt with system context
            full_prompt = f"""{self.system_prompt}

{context_str}

USER MESSAGE: {user_message}

Remember:
- Respond in the same language as the user (Hebrew or English)
- Use emojis and *emphasis*
- Be encouraging and practical
- Keep it concise but engaging"""

            # Generate response using the new client API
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
- Be motivating!

Example format:
*Monday:* 🏋️ Chest & Triceps (60min)
*Tuesday:* 🏃 Cardio (30min)
etc."""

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