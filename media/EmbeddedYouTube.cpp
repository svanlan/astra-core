#include "EmbeddedYouTube.h"
#include <QCoreApplication>
#include <QQuickWindow>
#include <atomic>

#ifdef Q_OS_ANDROID
#include <QJniObject>
#endif

namespace {
std::atomic<int> nextYouTubeId{1};
}

EmbeddedYouTube::EmbeddedYouTube(QQuickItem *parent)
    : QQuickItem(parent)
    , m_id(nextYouTubeId++)
{
    m_timer.setInterval(120);
    connect(&m_timer, &QTimer::timeout, this, &EmbeddedYouTube::sync);
    m_timer.start();
}

EmbeddedYouTube::~EmbeddedYouTube()
{
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "hideEmbedded", "(I)V", jint(m_id));
#endif
}

void EmbeddedYouTube::setActive(bool value)
{
    if (m_active == value)
        return;
    m_active = value;
    emit activeChanged();
    sync();
}

void EmbeddedYouTube::setInitialUrl(const QString &url)
{
    if (m_initialUrl == url)
        return;
    m_initialUrl = url;
    emit initialUrlChanged();
}

void EmbeddedYouTube::goBack()
{
#ifdef Q_OS_ANDROID
    const auto act = QJniObject::fromString(QStringLiteral("back"));
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "navEmbedded", "(Ljava/lang/String;)V", act.object());
#endif
}

void EmbeddedYouTube::goForward()
{
#ifdef Q_OS_ANDROID
    const auto act = QJniObject::fromString(QStringLiteral("forward"));
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "navEmbedded", "(Ljava/lang/String;)V", act.object());
#endif
}

void EmbeddedYouTube::goHome()
{
#ifdef Q_OS_ANDROID
    const auto act = QJniObject::fromString(QStringLiteral("home"));
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "navEmbedded", "(Ljava/lang/String;)V", act.object());
#endif
}

void EmbeddedYouTube::reload()
{
#ifdef Q_OS_ANDROID
    const auto act = QJniObject::fromString(QStringLiteral("reload"));
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "navEmbedded", "(Ljava/lang/String;)V", act.object());
#endif
}

void EmbeddedYouTube::enterFullscreen()
{
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "setEmbeddedFullscreen", "(Z)V", jboolean(true));
#endif
}

void EmbeddedYouTube::exitFullscreen()
{
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser", "setEmbeddedFullscreen", "(Z)V", jboolean(false));
#endif
}

void EmbeddedYouTube::sync()
{
#ifdef Q_OS_ANDROID
    if (!m_active || !window() || !isVisible() || width() < 200 || height() < 200) {
        if (m_shown) {
            QJniObject::callStaticMethod<void>(
                "org/astra/terminal/YouTubeBrowser", "hideEmbedded", "(I)V", jint(m_id));
            m_shown = false;
            m_last = QRect();
        }
        return;
    }
    const auto pos = mapToScene(QPointF(0, 0));
    const auto ratio = window()->devicePixelRatio();
    const QRect rect(
        qRound(pos.x() * ratio),
        qRound(pos.y() * ratio),
        qRound(width() * ratio),
        qRound(height() * ratio));
    if (rect == m_last && m_shown)
        return;
    m_last = rect;
    m_shown = true;
    const auto context = QNativeInterface::QAndroidApplication::context();
    const auto url = QJniObject::fromString(m_initialUrl);
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/YouTubeBrowser",
        "showEmbedded",
        "(Landroid/content/Context;ILjava/lang/String;IIII)V",
        context.object(),
        jint(m_id),
        url.object(),
        jint(rect.x()),
        jint(rect.y()),
        jint(rect.width()),
        jint(rect.height()));
#endif
}
