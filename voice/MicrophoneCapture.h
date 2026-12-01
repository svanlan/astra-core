#pragma once

#include <QAudioBuffer>
#include <QAudioDevice>
#include <QAudioSource>
#include <QPointer>
#include <memory>

class MicrophoneCapture final : public QObject
{
    Q_OBJECT

public:
    explicit MicrophoneCapture(QObject *parent = nullptr);
    static QAudioFormat formatFor(const QAudioDevice &device);
    QString start(const QAudioDevice &device);
    QAudioBuffer take();
    void discard();
    qreal readLevel();
    qint64 durationUs() const;
    static constexpr int limitSeconds = 60;

signals:
    void interrupted(const QString &message);

private:
    void readAvailable();
    void stop();

    std::unique_ptr<QAudioSource> m_source;
    QPointer<QIODevice> m_stream;
    QAudioFormat m_format;
    QByteArray m_frames;
    qsizetype m_measuredBytes = 0;
};
