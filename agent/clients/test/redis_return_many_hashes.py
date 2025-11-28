from datetime import datetime

import redis

client = redis.Redis(host="localhost", port=6379, decode_responses=True)


# key_to_set_1 = "test_2:1"
# value_to_set_1 = {"id": 111, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "message_count": 0}
# value_to_set_2 = {"id": 222, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "message_count": 1}
#
# result = client.hset(key_to_set_1, mapping=value_to_set_1)
# print(f"Set key '{key_to_set_1}' with '{result}' updated fields.")
#
# key_to_set_2 = "test_2:2"
# result = client.hset(key_to_set_2, mapping=value_to_set_2)
# print(f"Set key '{key_to_set_2}' with '{result}' updated fields.")

key_pattern = "test_2:*"
result = client.scan(match=key_pattern, _type="HASH")
print(f"Result value '{result}'.")


lua_function_v1 = """#!lua name=mylib
redis.register_function{
  function_name = "get_all_test_hashes",
  callback = function(keys, args)
    local key_pattern = keys[1]
    local cursor = "0"
    local result = {}

    repeat
      local reply = redis.call("SCAN", cursor, "MATCH", key_pattern)
      cursor = reply[1]
      local found_keys = reply[2]

      for _, key in ipairs(found_keys) do
        local hash = redis.call("HGETALL", key)
        table.insert(result, hash)
      end

    until cursor == "0"

    return result
  end
}
"""

lua_function_v2 = """#!lua name=mylib
local function array_to_map(arr)
    local map = {}
    for i = 1, #arr, 2 do
        map[arr[i]] = arr[i + 1]
    end
    return map
end

redis.register_function{
  function_name = "get_test_hashes_as_dicts",
  callback = function(keys, args)
    local cursor = "0"
    local result = {}

    repeat
      local reply = redis.call("SCAN", cursor, "MATCH", "test_2:*")
      cursor = reply[1]
      local keys_found = reply[2]

      for _, key in ipairs(keys_found) do
        local hash_array = redis.call("HGETALL", key)
        local hash_map = array_to_map(hash_array)
        table.insert(result, hash_map)
      end

    until cursor == "0"

    return result
  end
}
"""
client.function_load(lua_function_v1, replace=True)

# fcall_result = client.fcall("get_test_hashes_as_dicts", 0)
fcall_result = client.fcall("get_all_test_hashes", 1, key_pattern)
print(f"fcall_result={fcall_result}")
my_dicts = [dict(zip(res[::2], res[1::2])) for res in fcall_result]
print(my_dicts)
