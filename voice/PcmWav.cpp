#include "PcmWav.h"

#include <QDataStream>
#include <algorithm>
#include <cmath>

QByteArray encodePcmWav(const QAudioBuffer &buffer)
{
    const auto format = buffer.format();
    const int rate = format.sampleRate();
    if (!buffer.isValid() || rate < 8000 || rate > 96000 || buffer.frameCount() <= 0 ||
        buffer.frameCount() > rate * 60 || format.bytesPerSample() <= 0 || format.channelCount() <= 0)
        return {};

    const quint32 dataSize = buffer.frameCount() * 2;
    QByteArray wav;
    wav.reserve(44 + dataSize);
    QDataStream out(&wav, QIODeviceBase::WriteOnly);
    out.setByteOrder(QDataStream::LittleEndian);
    out.writeRawData("RIFF", 4);
    out << quint32(36 + dataSize);
    out.writeRawData("WAVEfmt ", 8);
    out << quint32(16) << quint16(1) << quint16(1) << quint32(rate)
        << quint32(rate * 2) << quint16(2) << quint16(16);
    out.writeRawData("data", 4);
    out << dataSize;

    const char *samples = buffer.constData<char>();
    for (int frame = 0; frame < buffer.frameCount(); ++frame) {
        float mono = 0;
        for (int channel = 0; channel < format.channelCount(); ++channel) {
            const float value = format.normalizedSampleValue(samples);
            if (std::isfinite(value))
                mono += value;
            samples += format.bytesPerSample();
        }
        out << qint16(std::clamp(mono / format.channelCount(), -1.0f, 1.0f) * 32767);
    }
    return wav;
}
