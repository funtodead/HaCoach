import logging
from flask import current_app, jsonify
import json
import requests
from app.services.gemini_service import gemini_service
import re


def log_http_response(response):
    logging.info(f"Status: {response.status_code}")
    logging.info(f"Content-type: {response.headers.get('content-type')}")
    logging.info(f"Body: {response.text}")


def get_text_message_input(recipient, text):
    return json.dumps(
        {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
    )


def generate_response(user_message: str, user_context: dict = None) -> str:
    """
    Generate AI response using Gemini AI

    Args:
        user_message: The message from the user
        user_context: Optional dict with user info (name, goal, experience_level, etc.)

    Returns:
        AI-generated fitness response with emojis and formatting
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


def process_whatsapp_message(body):
    """
    Process incoming WhatsApp message and send AI response
    """
    try:
        # Extract message data
        wa_id = body["entry"][0]["changes"][0]["value"]["contacts"][0]["wa_id"]
        name = body["entry"][0]["changes"][0]["value"]["contacts"][0]["profile"]["name"]
        message = body["entry"][0]["changes"][0]["value"]["messages"][0]
        message_body = message["text"]["body"]

        logging.info(f"Message from {name} ({wa_id}): {message_body}")

        # Create user context for Gemini
        user_context = {
            "name": name,
            "goal": "Not specified yet",  # You can store this in DB later
            "experience_level": "intermediate"  # You can store this in DB later
        }

        # Generate AI response using Gemini
        response = generate_response(message_body, user_context)

        # Optional: process formatting for WhatsApp (usually not needed with Gemini)
        # response = process_text_for_whatsapp(response)

        # Send response back to user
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