from datetime import datetime

import redis

client = redis.Redis(host="localhost", port=6379, decode_responses=True)

key_to_set = "test"
value_to_set = {"id": 111, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "message_count": 0}
result = client.hset(key_to_set, mapping=value_to_set)
print(f"Set key '{key_to_set}' with '{result}' updated fields.")

retrieve_result = client.hgetall(key_to_set)
print(f"Result value '{retrieve_result}'.")

client.delete(key_to_set)
after_delete = client.hgetall(key_to_set)
print(f"Result value after delete '{after_delete}'.")