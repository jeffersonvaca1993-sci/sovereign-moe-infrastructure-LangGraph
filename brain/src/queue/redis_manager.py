
import json
import os
import time
import redis.asyncio as redis
from typing import List, Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

class RedisManager:
    _instance = None
    
    def __init__(self):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.debounce_seconds = 3

    @classmethod
    def get_instance(cls):
        if not cls._instance:
            cls._instance = cls()
        return cls._instance

    async def push_message(self, conversation_id: int, message_content: str):
        """
        Push a message to the conversation queue and reset the debounce timer.
        """
        queue_key = f"chat:queue:{conversation_id}"
        debounce_key = f"chat:debounce:{conversation_id}"
        
        # 1. Push to list
        await self.redis.rpush(queue_key, message_content)
        
        # 2. Set debounce key (expiring flag)
        # We store the current timestamp to double-check later
        timestamp = time.time()
        await self.redis.set(debounce_key, str(timestamp), ex=self.debounce_seconds)
        
        # 3. Add to active set so worker knows which queues to check
        await self.redis.sadd("chat:active_queues", conversation_id)
        
        print(f"📥 [Redis] Queued message for Conv {conversation_id}. Debounce reset.")

    async def check_queues(self):
        """
        Check active queues. If debounce expired, return aggregated messages.
        Returns: List of (conversation_id, aggregated_content)
        """
        active_ids = await self.redis.smembers("chat:active_queues")
        results = []
        
        for conv_id_str in active_ids:
            conv_id = int(conv_id_str)
            debounce_key = f"chat:debounce:{conv_id}"
            queue_key = f"chat:queue:{conv_id}"
            
            # Check if debounce key exists
            is_waiting = await self.redis.exists(debounce_key)
            
            if not is_waiting:
                # Debounce expired! Process queue.
                messages = await self.redis.lrange(queue_key, 0, -1)
                
                if messages:
                    aggregated = " ".join(messages)
                    print(f"📤 [Redis] Debounce expired for {conv_id}. Aggregating {len(messages)} msgs.")
                    
                    # Atomic pop (delete list)
                    await self.redis.delete(queue_key)
                    await self.redis.srem("chat:active_queues", conv_id)
                    
                    results.append((conv_id, aggregated))
                else:
                    # Generic cleanup
                    await self.redis.srem("chat:active_queues", conv_id)
                    
        return results

    async def set_conversation_mode(self, conversation_id: int, mode: str):
        """
        Establece el modo de la conversación en Redis ('auto' o 'manual').
        Esto actúa como un interruptor rápido para evitar condiciones de carrera.
        """
        key = f"chat:mode:{conversation_id}"
        # Sin expiración o expiración larga (ej: 24h) para mantener estado caliente
        # Si no existe, se asume 'auto'.
        await self.redis.set(key, mode, ex=86400) # 24 horas
        print(f"🔒 [Redis] Modo conversación {conversation_id} establecido a: {mode}")

    async def get_conversation_mode(self, conversation_id: int) -> str:
        """
        Obtiene el modo actual desde Redis.
        Retorna 'auto' por defecto si no existe la clave.
        """
        key = f"chat:mode:{conversation_id}"
        mode = await self.redis.get(key)
        return mode if mode else "auto"

    async def close(self):
        await self.redis.close()
