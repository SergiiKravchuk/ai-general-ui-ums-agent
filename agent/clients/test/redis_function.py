import redis

client = redis.Redis(host="localhost", port=6379, decode_responses=True)

# key_to_set = "my_key"
# value_to_set = "Hello, Redis from Python!"
# client.set(key_to_set, value_to_set)
# print(f"Set key '{key_to_set}' with value '{value_to_set}'.")
#
# result = client.get(key_to_set)
# print(f"Result value '{result}'.")



# 1. Lua Lib
lua_code = """#!lua name=mylib
    redis.register_function('my_increment', function(keys, args)
        local current_value = redis.call('GET', keys[1])
        if not current_value then
            current_value = 0
        else
            current_value = tonumber(current_value)
        end
        local new_value = current_value + tonumber(args[1])
        redis.call('SET', keys[1], new_value)
        return new_value
    end)
"""

# 2. Load the function library
# client.execute_command("FUNCTION LOAD", lua_code, "REPLACE")
client.function_load(lua_code, replace=True)

# 3. Use FCALL to call the function
print("Increment by 3:", client.execute_command("FCALL", "my_increment", 1, "visits", 3))
print("Increment by 2:", client.execute_command("FCALL", "my_increment", 1, "visits", 2))
print("Final value:", client.get("visits"))
