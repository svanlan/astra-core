#pragma once

#include <QQuickItem>
#include <QRect>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class EmbeddedYouTube : public QQuickItem
{
    Q_OBJECT
    QML_ELEMENT
    Q_PROPERTY(bool active READ active WRITE setActive NOTIFY activeChanged)
    Q_PROPERTY(QString initialUrl READ initialUrl WRITE setInitialUrl NOTIFY initialUrlChanged)

public:
    explicit EmbeddedYouTube(QQuickItem *parent = nullptr);
    ~EmbeddedYouTube() override;

    bool active() const { return m_active; }
    void setActive(bool value);

    QString initialUrl() const { return m_initialUrl; }
    void setInitialUrl(const QString &url);

    Q_INVOKABLE void goBack();
    Q_INVOKABLE void goForward();
    Q_INVOKABLE void goHome();
    Q_INVOKABLE void reload();
    Q_INVOKABLE void enterFullscreen();
    Q_INVOKABLE void exitFullscreen();

signals:
    void activeChanged();
    void initialUrlChanged();

private:
    void sync();

    int m_id = 0;
    bool m_active = false;
    bool m_shown = false;
    QString m_initialUrl = QStringLiteral("https://www.youtube.com/");
    QRect m_last;
    QTimer m_timer;
};
