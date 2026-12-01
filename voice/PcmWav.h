#pragma once

#include <QAudioBuffer>
#include <QByteArray>

QByteArray encodePcmWav(const QAudioBuffer &buffer);
