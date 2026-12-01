#pragma once
#include <QQuickItem>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class EmbeddedVideo : public QQuickItem {
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(QString source READ source WRITE setSource NOTIFY sourceChanged)
    Q_PROPERTY(int generation READ generation WRITE setGeneration NOTIFY sourceChanged)
public:
    explicit EmbeddedVideo(QQuickItem *parent = nullptr);
    ~EmbeddedVideo() override;
    QString source() const { return m_source; }
    int generation() const { return m_generation; }
    void setSource(const QString &source);
    void setGeneration(int generation);
signals:
    void sourceChanged();
private:
    void sync();
    QString m_source;
    int m_id, m_generation = -1;
    QRect m_last;
    bool m_shown = false, m_dirty = true;
    QTimer m_timer;
};
