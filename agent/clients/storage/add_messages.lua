#!lua name=chatlib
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