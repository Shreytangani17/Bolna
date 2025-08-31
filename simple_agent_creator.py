#!/usr/bin/env python3
import asyncio
import json
import uuid
import redis.asyncio as redis
from dotenv import load_dotenv
import os

load_dotenv("local_setup/.env")

class SimpleAgentCreator:
    def __init__(self):
        self.redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
    
    async def create_agent(self, config):
        try:
            redis_pool = redis.ConnectionPool.from_url(self.redis_url, decode_responses=True)
            redis_client = redis.Redis.from_pool(redis_pool)
            
            agent_id = str(uuid.uuid4())
            
            agent_data = {
                "agent_name": config.get("agent_name", "Custom Agent"),
                "agent_type": "conversational",
                "llm_model": config.get("llm_model", "gpt-3.5-turbo"),
                "language": config.get("language", "english"),
                "voice_provider": config.get("voice_provider", "openai"),
                "voice_name": config.get("voice_name", "alloy"),
                "phone_number": config.get("phone_number"),
                "custom_prompt": config.get("prompt"),
                "assistant_status": "ready",
                "agent_welcome_message": f"Hello! I'm {config.get('agent_name', 'your assistant')}. How can I help you today?",
                "tasks": [{
                    "task_type": "conversation",
                    "tools_config": {
                        "llm_agent": {
                            "agent_flow_type": "streaming",
                            "model": config.get("llm_model", "gpt-3.5-turbo"),
                            "max_tokens": 150,
                            "temperature": 0.7,
                            "provider": "openai"
                        },
                        "transcriber": {
                            "provider": "deepgram",
                            "model": "nova-2",
                            "language": "en",
                            "stream": True
                        },
                        "synthesizer": {
                            "provider": "openai",
                            "provider_config": {
                                "voice": config.get("voice_name", "alloy"),
                                "model": "tts-1"
                            },
                            "stream": True
                        },
                        "input": {"provider": "default", "format": "wav"},
                        "output": {"provider": "default", "format": "wav"}
                    },
                    "toolchain": {
                        "execution": "parallel",
                        "pipelines": [["transcriber", "llm", "synthesizer"]]
                    }
                }]
            }
            
            await redis_client.set(agent_id, json.dumps(agent_data))
            
            if config.get("phone_number"):
                await redis_client.set(f"phone:{config['phone_number']}", agent_id)
            
            return agent_id
            
        except Exception as e:
            print(f"Error creating agent: {e}")
            return None

async def main():
    creator = SimpleAgentCreator()
    
    print("AI Simple Agent Creator")
    print("=" * 30)
    
    # Get user input
    name = input("Agent name: ").strip() or "Custom Agent"
    
    print("\nLLM Models:")
    print("1. gpt-3.5-turbo (Fast)")
    print("2. gpt-4 (Advanced)")
    
    model_choice = input("Choice (1-2): ").strip()
    llm_model = "gpt-4" if model_choice == "2" else "gpt-3.5-turbo"
    
    print("\nLanguages:")
    print("1. English")
    print("2. Spanish") 
    print("3. French")
    
    lang_choice = input("Choice (1-3): ").strip()
    languages = {"1": "english", "2": "spanish", "3": "french"}
    language = languages.get(lang_choice, "english")
    
    print("\nVoices:")
    print("1. alloy (Neutral)")
    print("2. echo (Male)")
    print("3. nova (Female)")
    print("4. shimmer (Female)")
    
    voice_choice = input("Choice (1-4): ").strip()
    voices = {"1": "alloy", "2": "echo", "3": "nova", "4": "shimmer"}
    voice_name = voices.get(voice_choice, "alloy")
    
    print("\nPhone Numbers:")
    phone_numbers = ["+1-555-0101", "+1-555-0102", "+1-555-0103", "+1-555-0104"]
    for i, phone in enumerate(phone_numbers, 1):
        print(f"{i}. {phone}")
    
    phone_choice = input("Choice (1-4): ").strip()
    try:
        phone_number = phone_numbers[int(phone_choice) - 1]
    except:
        phone_number = phone_numbers[0]
    
    prompt = input("\nAgent behavior prompt: ").strip() or "You are a helpful assistant."
    
    config = {
        "agent_name": name,
        "llm_model": llm_model,
        "language": language,
        "voice_provider": "openai",
        "voice_name": voice_name,
        "phone_number": phone_number,
        "prompt": prompt
    }
    
    print(f"\nCreating agent...")
    print(f"Name: {name}")
    print(f"Model: {llm_model}")
    print(f"Language: {language}")
    print(f"Voice: {voice_name}")
    print(f"Phone: {phone_number}")
    
    agent_id = await creator.create_agent(config)
    
    if agent_id:
        print(f"\nAgent created successfully!")
        print(f"Agent ID: {agent_id}")
        print(f"Phone Number: {phone_number}")
        print(f"\nUsers can now call {phone_number} to talk to your AI agent!")
        
        # Update .env file with this agent ID for testing
        env_path = "local_setup/.env"
        try:
            with open(env_path, 'r') as f:
                content = f.read()
            
            if "ASSISTANT_ID=" in content:
                content = content.replace(f"ASSISTANT_ID=test-agent-123", f"ASSISTANT_ID={agent_id}")
                content = content.replace(f"ASSISTANT_ID={agent_id.split('-')[0]}", f"ASSISTANT_ID={agent_id}")
            else:
                content += f"\nASSISTANT_ID={agent_id}"
            
            with open(env_path, 'w') as f:
                f.write(content)
            
            print(f"Updated .env with agent ID for testing")
        except Exception as e:
            print(f"Note: Could not update .env file: {e}")
    else:
        print("Failed to create agent")

if __name__ == "__main__":
    asyncio.run(main())