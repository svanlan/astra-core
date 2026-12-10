#pragma once

#include <cstdint>

struct SentinelHealth
{
    enum class State { Disarmed, Listening, Reconnecting, Degraded, Unavailable, Unknown };
    enum class Source { Unknown, Available, Unavailable };

    static State classify(bool armed, bool connected, bool listening, Source sound, bool videoFailed)
    {
        if (!armed) return State::Disarmed;
        if (!connected || sound == Source::Unavailable) return State::Unavailable;
        if (!listening) return State::Reconnecting;
        if (sound != Source::Available) return State::Unknown;
        return videoFailed ? State::Degraded : State::Listening;
    }

    static bool fresh(std::int64_t age, std::int64_t limit)
    {
        return age >= 0 && age < limit;
    }

    bool shouldNotify(State state, std::int64_t now, bool suppressed)
    {
        if (state == State::Disarmed || state == State::Listening) {
            failureSince = -1;
            notified = false;
            return false;
        }
        if (failureSince < 0) failureSince = now;
        if (notified || suppressed || now - failureSince < 45000) return false;
        notified = true;
        return true;
    }

private:
    std::int64_t failureSince = -1;
    bool notified = false;
};
