#!/usr/bin/env python3
import asyncio
import json
import base64
import random
import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from dotenv import load_dotenv
import os
import uvicorn

load_dotenv("local_setup/.env")

app = FastAPI()
redis_pool = redis.ConnectionPool.from_url(os.getenv('REDIS_URL'), decode_responses=True)
redis_client = redis.Redis.from_pool(redis_pool)

async def speech_to_text(audio_data):
    # Mock speech recognition - replace with real API
    return "I heard your voice message"

async def generate_ai_response(text, agent_config):
    prompt = agent_config.get("custom_prompt", "You are a helpful assistant.")
    
    responses = [
        f"Thank you for saying: {text}. How else can I help you?",
        f"I understand you said: {text}. What would you like to know?",
        f"Based on what you told me: {text}, I'm here to assist you further.",
        f"As your {agent_config.get('agent_name', 'assistant')}, I heard: {text}. What's next?"
    ]
    
    return random.choice(responses)

async def text_to_speech(text, voice_name):
    # Mock TTS - returns base64 encoded beep sound
    # Replace with real OpenAI TTS API
    
    # Generate simple audio placeholder
    audio_bytes = b'\x00' * 2000  # 2000 bytes of silence
    return base64.b64encode(audio_bytes).decode('utf-8')

@app.websocket("/chat/v1/{agent_id}")
async def websocket_endpoint(websocket: WebSocket, agent_id: str):
    await websocket.accept()
    
    try:
        # Get agent config
        agent_data = await redis_client.get(agent_id)
        if not agent_data:
            await websocket.send_text(json.dumps({"type": "error", "message": "Agent not found"}))
            return
        
        agent_config = json.loads(agent_data)
        
        # Send welcome message as audio
        welcome_msg = agent_config.get("agent_welcome_message", "Hello! How can I help you?")
        welcome_audio = await text_to_speech(welcome_msg, agent_config.get("voice_name", "alloy"))
        
        await websocket.send_text(json.dumps({
            "type": "audio", 
            "data": welcome_audio,
            "text": welcome_msg
        }))
        
        while True:
            # Receive message
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "audio":
                # Convert speech to text
                text = await speech_to_text(message.get("data"))
                
                # Generate AI response
                ai_response = await generate_ai_response(text, agent_config)
                
                # Convert response to speech
                response_audio = await text_to_speech(ai_response, agent_config.get("voice_name", "alloy"))
                
                await websocket.send_text(json.dumps({
                    "type": "audio",
                    "data": response_audio,
                    "text": ai_response
                }))
                
            elif message.get("type") == "text":
                # Handle text input
                ai_response = await generate_ai_response(message.get("data"), agent_config)
                response_audio = await text_to_speech(ai_response, agent_config.get("voice_name", "alloy"))
                
                await websocket.send_text(json.dumps({
                    "type": "audio",
                    "data": response_audio,
                    "text": ai_response
                }))
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print("Starting Voice Call Server on http://localhost:5003")
    uvicorn.run(app, host="0.0.0.0", port=5003)