from datetime import datetime

import redis

client = redis.Redis(host="localhost", port=6379, decode_responses=True)

key_to_set = "ch:42:112"
value_to_set = {"id": 111, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "message_count": 0}
result = client.hset(key_to_set, mapping=value_to_set)
print(f"Set key '{key_to_set}' with '{result}' updated fields.")

retrieve_result = client.hgetall(key_to_set)
print(f"Result value '{retrieve_result}'.")


lua_code_v1 = """#!lua name=chatlib
redis.register_function{
    function_name = "add_message",
    callback = function(keys, args)
        local meta_key = keys[1]
        local messages_key = keys[2]

        local message_text = args[1]
        local timestamp = redis.call("TIME")[1]

        redis.call("HSET", meta_key, "updated_at", timestamp)
        redis.call("HINCRBY", meta_key, "message_count", 1)

        redis.call("RPUSH", messages_key, message_text)

        return "OK"
    end
}
"""

lua_code_v2 = """#!lua name=chatlib
redis.register_function{
    function_name = "add_messages",
    callback = function(keys, args)
        local meta_key = keys[1]
        local messages_key = keys[2]

        if #args < 2 then
            -- At least 1 timestamp + 1 message required
            return redis.error_reply("NO_MESSAGES")
        end

        local timestamp = args[1]

        -- Messages start from args[2]
        local messages = {}
        for i = 2, #args do
            messages[#messages + 1] = args[i]
        end

        local message_count = #messages

        -- Update metadata
        redis.call("HSET", meta_key, "updated_at", timestamp)
        redis.call("HINCRBY", meta_key, "message_count", message_count)

        -- Insert messages
        redis.call("RPUSH", messages_key, unpack(messages))

        return message_count
    end
}
"""
#
client.function_load(lua_code_v2, replace=True)

chat_key = "ch:42:112"
message_key = "cm:42:112"

messages = [
    "new message",
    "new message2"
]
updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

fcall_result = client.fcall("add_messages", 2, chat_key, message_key, updated_at, *messages)
print(f"fcall_result={fcall_result}")

print(f"Chat value '{client.hgetall(chat_key)}'.")
print(f"Message values '{client.lrange(message_key, 0, -1)}'.")

