#include "../voice/SentinelHealth.h"
#include <cassert>

int main()
{
    using State = SentinelHealth::State;
    using Source = SentinelHealth::Source;
    const auto classify = SentinelHealth::classify;
    assert(classify(false, false, false, Source::Unknown, false) == State::Disarmed);
    assert(classify(true, false, true, Source::Available, false) == State::Unavailable);
    assert(classify(true, true, false, Source::Available, false) == State::Reconnecting);
    assert(classify(true, true, true, Source::Unavailable, false) == State::Unavailable);
    assert(!SentinelHealth::fresh(30000, 30000));
    assert(SentinelHealth::fresh(29999, 30000));
    assert(classify(true, true, true, Source::Unknown, false) == State::Unknown);
    assert(classify(true, true, true, Source::Available, true) == State::Degraded);
    assert(classify(true, true, true, Source::Available, false) == State::Listening);

    SentinelHealth warning;
    assert(!warning.shouldNotify(State::Reconnecting, 0, false));
    assert(!warning.shouldNotify(State::Unavailable, 44999, false));
    assert(!warning.shouldNotify(State::Unavailable, 45000, true));
    assert(warning.shouldNotify(State::Degraded, 46000, false));
    assert(!warning.shouldNotify(State::Unavailable, 90000, false));
    assert(!warning.shouldNotify(State::Listening, 91000, false));
    assert(!warning.shouldNotify(State::Unknown, 92000, false));
    assert(warning.shouldNotify(State::Unknown, 137000, false));
    assert(!warning.shouldNotify(State::Disarmed, 138000, false));
}
