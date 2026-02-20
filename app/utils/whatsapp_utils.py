import logging
from flask import current_app, jsonify
import json
import requests
from app.services.gemini_service import gemini_service
from app.services.supabase_service import supabase_service
import re
from datetime import datetime, timedelta

# Simple in-memory storage for pending changes (in production, use Redis or DB)
pending_changes = {}


def log_http_response(response):
    logging.info(f"Status: {response.status_code}")
    logging.info(f"Content-type: {response.headers.get('content-type')}")
    logging.info(f"Body: {response.text}")


def get_text_message_input(recipient, text):
    return json.dumps(
        {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
    )


def get_interactive_buttons_input(recipient, body_text, buttons):
    """
    Create interactive button message for WhatsApp
    """
    return json.dumps(
        {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {
                    "text": body_text
                },
                "action": {
                    "buttons": buttons
                }
            }
        }
    )


def generate_response(user_message: str, user_context: dict = None) -> str:
    """
    Generate AI response using Gemini AI
    """
    return gemini_service.generate_fitness_response(user_message, user_context)


def send_message(data):
    headers = {
        "Content-type": "application/json",
        "Authorization": f"Bearer {current_app.config['ACCESS_TOKEN']}",
    }

    url = f"https://graph.facebook.com/{current_app.config['VERSION']}/{current_app.config['PHONE_NUMBER_ID']}/messages"

    try:
        response = requests.post(
            url, data=data, headers=headers, timeout=10
        )
        response.raise_for_status()
    except requests.Timeout:
        logging.error("Timeout occurred while sending message")
        return jsonify({"status": "error", "message": "Request timed out"}), 408
    except requests.RequestException as e:
        logging.error(f"Request failed due to: {e}")
        logging.error(f"Response body: {e.response.text if hasattr(e, 'response') else 'N/A'}")
        return jsonify({"status": "error", "message": "Failed to send message"}), 500
    else:
        log_http_response(response)
        return response


def process_text_for_whatsapp(text):
    # Remove brackets
    pattern = r"\【.*?\】"
    text = re.sub(pattern, "", text).strip()

    # Pattern to find double asterisks including the word(s) in between
    pattern = r"\*\*(.*?)\*\*"
    replacement = r"*\1*"

    # Substitute occurrences of the pattern with the replacement
    whatsapp_style_text = re.sub(pattern, replacement, text)

    return whatsapp_style_text


def send_goal_options(wa_id: str, name: str):
    """
    Send interactive buttons asking user for their fitness goal (Hebrew)
    """
    buttons = [
        {"type": "reply", "reply": {"id": "goal_muscle", "title": "💪 בנייה שרירים"}},
        {"type": "reply", "reply": {"id": "goal_fat_loss", "title": "🔥 ירידת משקל"}},
        {"type": "reply", "reply": {"id": "goal_endurance", "title": "⚡ סיבולת"}},
    ]

    body_text = f"🎯 *מה היעד הספורטיבי שלך, {name}?*\n\nבחר אחת מהאפשרויות:"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Goal options sent to {wa_id}")


def send_level_options(wa_id: str):
    """
    Send interactive buttons asking user for their experience level (Hebrew)
    """
    buttons = [
        {"type": "reply", "reply": {"id": "level_beginner", "title": "🟢 מתחיל"}},
        {"type": "reply", "reply": {"id": "level_intermediate", "title": "🟡 בינוני"}},
        {"type": "reply", "reply": {"id": "level_advanced", "title": "🔴 מתקדם"}},
    ]

    body_text = "📊 *מה הרמה שלך בתרגול?*\n\nבחר את רמת ההתנסות שלך:"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Level options sent to {wa_id}")


def send_confirm_goal_change(wa_id: str, new_goal: str):
    """
    Send confirmation button for goal change
    """
    buttons = [
        {"type": "reply", "reply": {"id": "confirm_goal", "title": "✅ כן"}},
        {"type": "reply", "reply": {"id": "cancel_goal", "title": "❌ לא"}},
    ]

    body_text = f"🎯 *אתה בטוח שאתה רוצה לשנות את היעד ל {new_goal}?*"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Goal change confirmation sent to {wa_id} for {new_goal}")

    # Store pending change
    pending_changes[wa_id] = {"type": "goal", "value": new_goal}


def send_confirm_level_change(wa_id: str, new_level: str):
    """
    Send confirmation button for level change
    """
    level_hebrew = {
        "beginner": "מתחיל",
        "intermediate": "בינוני",
        "advanced": "מתקדם"
    }

    buttons = [
        {"type": "reply", "reply": {"id": "confirm_level", "title": "✅ כן"}},
        {"type": "reply", "reply": {"id": "cancel_level", "title": "❌ לא"}},
    ]

    body_text = f"📊 *אתה בטוח שאתה רוצה לשנות את הרמה ל {level_hebrew.get(new_level, new_level)}?*"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Level change confirmation sent to {wa_id} for {new_level}")

    # Store pending change
    pending_changes[wa_id] = {"type": "level", "value": new_level}


def send_confirm_reminder(wa_id: str, reminder_text: str, reminder_details: dict):
    """
    Send confirmation button for reminder creation
    """
    buttons = [
        {"type": "reply", "reply": {"id": "confirm_reminder", "title": "✅ כן"}},
        {"type": "reply", "reply": {"id": "cancel_reminder", "title": "❌ לא"}},
    ]

    # Format the confirmation message
    time_str = reminder_details.get('time', 'זמן לא צוין')
    when_str = reminder_details.get('when', 'מחר')  # היום or מחר
    reminder_type = reminder_details.get('reminder_type', 'workout')

    # Different message for supplements vs workouts
    if reminder_type == "supplement":
        body_text = f"💊 *מוסיף לך תזכורת לתוסף תזונה*\n\n{reminder_text} {when_str} בשעה {time_str}?"
    else:
        body_text = f"🔔 *מוסיף לך תזכורת לאימון*\n\n{reminder_text} {when_str} בשעה {time_str}?"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Reminder confirmation sent to {wa_id}")

    # Store pending reminder
    pending_changes[wa_id] = {"type": "reminder", "details": reminder_details}


def send_confirm_reminder_frequency(wa_id: str, activity: str, time: str, reminder_type: str = "workout"):
    """
    Ask if user wants this reminder to repeat
    For workouts: weekly or once
    For supplements: daily or once
    """
    if reminder_type == "supplement":
        buttons = [
            {"type": "reply", "reply": {"id": "confirm_repeat", "title": "✅ כל יום"}},
            {"type": "reply", "reply": {"id": "cancel_repeat", "title": "❌ פעם אחת בלבד"}},
        ]
        body_text = f"🔄 *האם תרצה להוסיף את התזכורת הזאת כל יום בשעה {time}?*"
    else:
        buttons = [
            {"type": "reply", "reply": {"id": "confirm_repeat", "title": "✅ כל שבוע"}},
            {"type": "reply", "reply": {"id": "cancel_repeat", "title": "❌ פעם אחת בלבד"}},
        ]
        body_text = f"🔄 *האם תרצה להוסיף את התזכורת הזאת כל שבוע בשעה {time}?*"

    data = get_interactive_buttons_input(wa_id, body_text, buttons)
    send_message(data)
    logging.info(f"Reminder frequency confirmation sent to {wa_id}")

def map_button_id_to_goal(button_id: str) -> str:
    """
    Map button ID to goal name
    """
    mapping = {
        "goal_muscle": "Muscle Gain",
        "goal_fat_loss": "Fat Loss",
        "goal_endurance": "Endurance",
    }
    return mapping.get(button_id)


def map_button_id_to_level(button_id: str) -> str:
    """
    Map button ID to experience level
    """
    mapping = {
        "level_beginner": "beginner",
        "level_intermediate": "intermediate",
        "level_advanced": "advanced",
    }
    return mapping.get(button_id)


def parse_time_string(time_str: str) -> str:
    """
    Parse time string like "10:00" or "10" into HH:MM format
    """
    try:
        # If it's just a number, assume it's hours
        if time_str.isdigit():
            return f"{int(time_str):02d}:00"
        # If it has colon, return as is
        elif ":" in time_str:
            return time_str
        else:
            return "10:00"  # Default
    except:
        return "10:00"


def needs_user_setup(user: dict) -> bool:
    """
    Check if user hasn't provided their goal and level yet
    """
    if not user:
        return True

    goal_not_set = user.get('goal') == 'Not specified'
    level_not_set = user.get('experience_level') == 'beginner'

    # If both are defaults, user needs setup
    return goal_not_set and level_not_set


def process_whatsapp_message(body):
    """
    Process incoming WhatsApp message with support for:
    - Goal/level changes
    - Reminder creation
    - Natural conversation
    """
    try:
        # Extract message data
        wa_id = body["entry"][0]["changes"][0]["value"]["contacts"][0]["wa_id"]
        name = body["entry"][0]["changes"][0]["value"]["contacts"][0]["profile"]["name"]
        message = body["entry"][0]["changes"][0]["value"]["messages"][0]
        message_type = message.get("type", "text")

        # Handle different message types
        if message_type == "text":
            message_body = message["text"]["body"]
            button_id = None
        elif message_type == "interactive":
            button_id = message.get("interactive", {}).get("button_reply", {}).get("id")
            message_body = message.get("interactive", {}).get("button_reply", {}).get("title", "")
        else:
            message_body = ""
            button_id = None

        logging.info(f"Message from {name} ({wa_id}): {message_body}")
        if button_id:
            logging.info(f"Button selected: {button_id}")

        # ============ GET OR CREATE USER IN DATABASE ============
        user = supabase_service.get_or_create_user(wa_id, name)

        if not user:
            logging.error(f"Failed to get/create user {wa_id}")
            error_response = "❌ מצטער, לא הצלחתי לעבד את הבקשה. אנא נסה שוב."
            data = get_text_message_input(wa_id, error_response)
            send_message(data)
            return

        # ============ HANDLE BUTTON RESPONSES (Initial Setup) ============
        if button_id:
            # Handle goal selection (initial setup)
            if button_id.startswith("goal_"):
                goal = map_button_id_to_goal(button_id)
                if goal:
                    supabase_service.update_user_goal(wa_id, goal)
                    confirmation = f"✅ היעד עודכן ל- *{goal}*! 💪"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"Updated goal for {wa_id}: {goal}")

                # Now ask for level
                send_level_options(wa_id)
                return

            # Handle level selection (initial setup)
            elif button_id.startswith("level_"):
                level = map_button_id_to_level(button_id)
                if level:
                    supabase_service.update_user_level(wa_id, level)
                    level_names = {
                        "beginner": "מתחיל 🟢",
                        "intermediate": "בינוני 🟡",
                        "advanced": "מתקדם 🔴"
                    }
                    confirmation = f"✅ הרמה עודכנה ל- *{level_names.get(level)}*!"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"Updated level for {wa_id}: {level}")

                # Setup complete!
                welcome = f"🎉 *אהלן וברוכים הבאים {name}!*\n\nעכשיו אני מוכן להעניק לך עצות אימון מתאימות!"
                data = get_text_message_input(wa_id, welcome)
                send_message(data)
                return

            # ============ HANDLE CHANGE CONFIRMATIONS ============
            # Handle goal change confirmation
            elif button_id == "confirm_goal":
                if wa_id in pending_changes and pending_changes[wa_id]["type"] == "goal":
                    new_goal = pending_changes[wa_id]["value"]
                    supabase_service.update_user_goal(wa_id, new_goal)
                    del pending_changes[wa_id]

                    confirmation = f"✅ היעד עודכן ל- *{new_goal}*! 💪"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"Goal updated in DB for {wa_id}: {new_goal}")
                return

            elif button_id == "cancel_goal":
                if wa_id in pending_changes:
                    del pending_changes[wa_id]
                cancel_msg = "❌ בטל. היעד נשמר כפי שהיה."
                data = get_text_message_input(wa_id, cancel_msg)
                send_message(data)
                return

            # Handle level change confirmation
            elif button_id == "confirm_level":
                if wa_id in pending_changes and pending_changes[wa_id]["type"] == "level":
                    new_level = pending_changes[wa_id]["value"]
                    supabase_service.update_user_level(wa_id, new_level)
                    del pending_changes[wa_id]

                    level_names = {
                        "beginner": "מתחיל 🟢",
                        "intermediate": "בינוני 🟡",
                        "advanced": "מתקדם 🔴"
                    }
                    confirmation = f"✅ הרמה עודכנה ל- *{level_names.get(new_level)}*!"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"Level updated in DB for {wa_id}: {new_level}")
                return

            elif button_id == "cancel_level":
                if wa_id in pending_changes:
                    del pending_changes[wa_id]
                cancel_msg = "❌ בטל. הרמה נשמרה כפי שהיתה."
                data = get_text_message_input(wa_id, cancel_msg)
                send_message(data)
                return

            # ============ HANDLE REMINDER CONFIRMATIONS ============
            elif button_id == "confirm_reminder":
                if wa_id in pending_changes and pending_changes[wa_id]["type"] == "reminder":
                    reminder_details = pending_changes[wa_id]["details"]
                    activity = reminder_details.get('activity')
                    time_str = reminder_details.get('time', '10:00')
                    reminder_type = reminder_details.get('reminder_type', 'workout')  # NEW

                    # Ask about frequency
                    send_confirm_reminder_frequency(wa_id, activity, time_str, reminder_type)  # UPDATED
                    return

            elif button_id == "cancel_reminder":
                if wa_id in pending_changes:
                    del pending_changes[wa_id]
                cancel_msg = "❌ בטל. התזכורת לא הוצמדה."
                data = get_text_message_input(wa_id, cancel_msg)
                send_message(data)
                return

            # Handle repeat frequency - FIXED
            elif button_id == "confirm_repeat":
                if wa_id in pending_changes and pending_changes[wa_id]["type"] == "reminder":
                    reminder_details = pending_changes[wa_id]["details"]
                    activity = reminder_details.get('activity')
                    scheduled_time_iso = reminder_details.get('scheduled_time_iso')
                    day_of_week = reminder_details.get('day_of_week')
                    time_str = reminder_details.get('time', '10:00')
                    reminder_type = reminder_details.get('reminder_type', 'workout')  # NEW

                    # Convert to UTC (subtract timezone offset)
                    from datetime import timezone
                    scheduled_dt = datetime.fromisoformat(scheduled_time_iso)
                    offset = datetime.now(timezone.utc).astimezone().utcoffset()
                    utc_time = (scheduled_dt - offset).isoformat() + "Z"

                    # Format reminder text based on type
                    if reminder_type == "supplement":
                        reminder_text = f"💊 תוסף תזונה: {activity}"
                        frequency = "daily"  # Supplements default to daily
                    else:
                        reminder_text = f"🏋️ אימון: {activity}"
                        frequency = "weekly"  # Workouts default to weekly

                    supabase_service.create_reminder(
                        user_id=user.get('id'),
                        reminder_text=reminder_text,
                        scheduled_time=utc_time,
                        frequency=frequency,
                        repeat_day_of_week=day_of_week if frequency == "weekly" else None
                    )
                    del pending_changes[wa_id]

                    confirmation = f"✅ התזכורת הוצמדה! כל שבוע בשעה {time_str} 🔔"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"Recurring reminder created for {wa_id}: {activity}")
                return


            elif button_id == "cancel_repeat":
                if wa_id in pending_changes and pending_changes[wa_id]["type"] == "reminder":
                    reminder_details = pending_changes[wa_id]["details"]
                    activity = reminder_details.get('activity')
                    scheduled_time_iso = reminder_details.get('scheduled_time_iso')
                    time_str = reminder_details.get('time', '10:00')
                    when_str = reminder_details.get('when', 'מחר')
                    reminder_type = reminder_details.get('reminder_type', 'workout')

                    # DEBUG LOGGING

                    logging.info(f"🔍 DEBUG: reminder_details = {reminder_details}")
                    logging.info(f"🔍 DEBUG: scheduled_time_iso = {scheduled_time_iso}")
                    logging.info(f"🔍 DEBUG: user_id = {user.get('id')}")
                    logging.info(f"🔍 DEBUG: activity = {activity}")
                    # Check if scheduled_time_iso is None

                    if not scheduled_time_iso:
                        logging.error("❌ ERROR: scheduled_time_iso is None! Gemini didn't parse the time correctly!")
                        error_msg = "❌ מצטער, לא הצלחתי להבין את הזמן. אנא נסה שוב."
                        data = get_text_message_input(wa_id, error_msg)
                        send_message(data)
                        del pending_changes[wa_id]
                        return

                    from datetime import timezone
                    scheduled_dt = datetime.fromisoformat(scheduled_time_iso)
                    offset = datetime.now(timezone.utc).astimezone().utcoffset()
                    utc_time = (scheduled_dt - offset).isoformat() + "Z"

                    if reminder_type == "supplement":
                        reminder_text = f"💊 תוסף תזונה: {activity}"
                    else:
                        reminder_text = f"🏋️ אימון: {activity}"

                    result = supabase_service.create_reminder(

                        user_id=user.get('id'),
                        reminder_text=reminder_text,
                        scheduled_time=utc_time,
                        frequency="once"

                    )
                    logging.info(f"🔍 DEBUG: create_reminder result = {result}")
                    if result:
                        logging.info(f"✅ SUCCESS: Reminder saved to DB with ID {result.get('id')}")
                    else:
                        logging.error("❌ ERROR: create_reminder returned None!")
                    del pending_changes[wa_id]
                    confirmation = f"✅ התזכורת הוצמדה {when_str} בשעה {time_str} 🔔"
                    data = get_text_message_input(wa_id, confirmation)
                    send_message(data)
                    logging.info(f"One-time reminder created for {wa_id}: {activity}")
                return

        # ============ CHECK IF USER NEEDS SETUP ============
        if needs_user_setup(user):
            logging.info(f"User {wa_id} needs setup - asking for goals")
            send_goal_options(wa_id, name)
            return

        # ============ DETECT IF USER WANTS TO CHANGE GOAL/LEVEL ============
        detection_result = gemini_service.detect_goal_level_change(
            message_body,
            user.get('goal', 'Not specified'),
            user.get('experience_level', 'beginner')
        )

        if detection_result.get('is_change_request') and detection_result.get('confidence', 0) > 0.6:
            logging.info(f"Change request detected for {wa_id}: {detection_result}")

            # Handle goal change
            if detection_result.get('change_type') in ['goal', 'both'] and detection_result.get('detected_goal'):
                new_goal = detection_result.get('detected_goal')
                send_confirm_goal_change(wa_id, new_goal)
                return

            # Handle level change
            elif detection_result.get('change_type') in ['level', 'both'] and detection_result.get('detected_level'):
                new_level = detection_result.get('detected_level')
                send_confirm_level_change(wa_id, new_level)
                return

        # ============ DETECT IF USER WANTS TO CREATE A REMINDER ============
        reminder_detection = gemini_service.detect_reminder_request(message_body)

        if reminder_detection.get('is_reminder_request') and reminder_detection.get('confidence', 0) > 0.6:
            logging.info(f"Reminder request detected for {wa_id}: {reminder_detection}")

            activity = reminder_detection.get('activity', 'אימון')
            scheduled_time_iso = reminder_detection.get('scheduled_time_iso')
            frequency = reminder_detection.get('frequency', 'once')
            day_of_week = reminder_detection.get('day_of_week')

            # Parse the scheduled time to extract the readable time
            try:
                scheduled_dt = datetime.fromisoformat(scheduled_time_iso)
                time_str = scheduled_dt.strftime("%H:%M")

                # Determine if it's "היום" (today) or "מחר" (tomorrow)
                now = datetime.now()
                scheduled_date = scheduled_dt.date()
                today = now.date()
                tomorrow = today + timedelta(days=1)

                if scheduled_date == today:
                    when_str = "היום"
                elif scheduled_date == tomorrow:
                    when_str = "מחר"
                else:
                    when_str = scheduled_dt.strftime("%A")

            except Exception as e:
                logging.error(f"Error parsing time: {e}")
                time_str = "10:00"
                when_str = "מחר"

            # Send confirmation with correct time and date
            reminder_details = {
                "activity": activity,
                "time": time_str,
                "scheduled_time_iso": scheduled_time_iso,
                "frequency": frequency,
                "day_of_week": day_of_week,
                "when": when_str,
                "reminder_type": reminder_detection.get('reminder_type', 'workout')

            }
            send_confirm_reminder(wa_id, activity, reminder_details)
            return

        # ============ BUILD USER CONTEXT FROM DATABASE ============
        user_context = {
            "name": user.get('name', name),
            "goal": user.get('goal', 'Not specified'),
            "experience_level": user.get('experience_level', 'beginner')
        }

        logging.info(f"User context: {user_context}")

        # ============ GENERATE AI RESPONSE ============
        response = generate_response(message_body, user_context)

        # ============ SEND RESPONSE ============
        data = get_text_message_input(wa_id, response)
        send_message(data)

        logging.info(f"Response sent to {name}")

    except KeyError as e:
        logging.error(f"Missing key in message body: {e}")
    except Exception as e:
        logging.error(f"Error processing WhatsApp message: {e}")


def is_valid_whatsapp_message(body):
    """
    Check if the incoming webhook event has a valid WhatsApp message structure.
    """
    return (
            body.get("object")
            and body.get("entry")
            and body["entry"][0].get("changes")
            and body["entry"][0]["changes"][0].get("value")
            and body["entry"][0]["changes"][0]["value"].get("messages")
            and body["entry"][0]["changes"][0]["value"]["messages"][0]
    )