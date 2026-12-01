#include "MicrophoneCapture.h"

#include <QIODevice>
#include <algorithm>
#include <cmath>

MicrophoneCapture::MicrophoneCapture(QObject *parent) : QObject(parent) {}

QAudioFormat MicrophoneCapture::formatFor(const QAudioDevice &device)
{
    if (device.isNull())
        return {};

    for (const int rate : {16000, device.preferredFormat().sampleRate(), 48000, 44100}) {
        QAudioFormat format;
        format.setSampleRate(rate);
        format.setChannelCount(1);
        format.setSampleFormat(QAudioFormat::Int16);
        if (device.isFormatSupported(format))
            return format;
    }
    return device.preferredFormat();
}

QString MicrophoneCapture::start(const QAudioDevice &device)
{
    discard();
    m_format = formatFor(device);
    if (!m_format.isValid())
        return tr("The microphone has no supported PCM format.");

    m_source = std::make_unique<QAudioSource>(device, m_format);
    m_stream = m_source->start();
    if (!m_stream || m_source->error() != QtAudio::NoError) {
        stop();
        return tr("Could not open the microphone. Check access and try another input.");
    }

    connect(m_stream, &QIODevice::readyRead, this, &MicrophoneCapture::readAvailable);
    const QPointer<QAudioSource> source(m_source.get());
    connect(m_source.get(), &QAudioSource::stateChanged, this,
            [this, source](QtAudio::State state) {
        if (state == QtAudio::StoppedState && source && source == m_source.get()) {
            emit interrupted(tr("The microphone stream stopped unexpectedly (audio error %1).")
                                 .arg(int(m_source->error())));
        }
    }, Qt::QueuedConnection);
    return {};
}

void MicrophoneCapture::readAvailable()
{
    if (!m_stream)
        return;
    const auto capacity = m_format.bytesForDuration(limitSeconds * 1000000LL);
    const auto remaining = qsizetype(capacity) - m_frames.size();
    if (remaining > 0)
        m_frames.append(m_stream->read(remaining));
}

qreal MicrophoneCapture::readLevel()
{
    readAvailable();
    const auto stride = m_format.bytesPerSample();
    if (stride <= 0)
        return 0;

    qreal peak = 0;
    while (m_measuredBytes + stride <= m_frames.size()) {
        const float value = m_format.normalizedSampleValue(m_frames.constData() + m_measuredBytes);
        if (std::isfinite(value))
            peak = std::max(peak, qreal(std::abs(value)));
        m_measuredBytes += stride;
    }
    return std::clamp(peak, qreal(0), qreal(1));
}

qint64 MicrophoneCapture::durationUs() const
{
    return m_format.durationForBytes(m_frames.size());
}

QAudioBuffer MicrophoneCapture::take()
{
    readAvailable();
    stop();
    m_frames.truncate(m_format.bytesForFrames(m_format.framesForBytes(m_frames.size())));
    const QAudioBuffer buffer(m_frames, m_format);
    discard();
    return buffer;
}

void MicrophoneCapture::discard()
{
    stop();
    m_frames.clear();
    m_measuredBytes = 0;
}

void MicrophoneCapture::stop()
{
    if (m_stream)
        disconnect(m_stream, nullptr, this, nullptr);
    if (m_source) {
        disconnect(m_source.get(), nullptr, this, nullptr);
        m_source->stop();
        m_source.reset();
    }
    m_stream = nullptr;
}
