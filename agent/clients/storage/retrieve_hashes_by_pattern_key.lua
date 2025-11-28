#!lua name=mylib
redis.register_function{
  function_name = "get_all_hashes_by_key",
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