#include "EmbeddedVideo.h"
#include <QQuickWindow>
#include <QCoreApplication>
#include <atomic>
#ifdef Q_OS_ANDROID
#include <QJniObject>
#endif
namespace { std::atomic<int> nextId{1}; }
EmbeddedVideo::EmbeddedVideo(QQuickItem *parent):QQuickItem(parent),m_id(nextId++) {
    m_timer.setInterval(100);
    connect(&m_timer,&QTimer::timeout,this,&EmbeddedVideo::sync);
    m_timer.start();
}
EmbeddedVideo::~EmbeddedVideo() {
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>("org/astra/terminal/NativeMediaBridge","hide","(I)V",jint(m_id));
#endif
}
void EmbeddedVideo::setSource(const QString &source) {if(m_source!=source){m_source=source;m_dirty=true;emit sourceChanged();sync();}}
void EmbeddedVideo::setGeneration(int value) {
    if(m_generation==value)return;
    const bool initial = m_generation < 0;
    m_generation=value; m_dirty=true;
#ifdef Q_OS_ANDROID
    if (!initial) QJniObject::callStaticMethod<void>("org/astra/terminal/NativeMediaBridge","reset","()V");
#endif
    emit sourceChanged();sync();
}
void EmbeddedVideo::sync() {
#ifdef Q_OS_ANDROID
    if(!window()||!isVisible()||m_source.isEmpty()||width()<200||height()<200) {
        if(m_shown)QJniObject::callStaticMethod<void>("org/astra/terminal/NativeMediaBridge","hide","(I)V",jint(m_id));
        m_shown=false;return;
    }
    const auto position=mapToScene(QPointF(0,0));
    const auto ratio=window()->devicePixelRatio();
    const QRect rect(qRound(position.x()*ratio),qRound(position.y()*ratio),qRound(width()*ratio),qRound(height()*ratio));
    if(rect==m_last&&m_shown&&!m_dirty)return;
    m_last=rect;m_shown=true;m_dirty=false;
    const auto context=QNativeInterface::QAndroidApplication::context();
    const auto url=QJniObject::fromString(m_source);
    QJniObject::callStaticMethod<void>("org/astra/terminal/NativeMediaBridge","show",
        "(Landroid/content/Context;ILjava/lang/String;IIII)V",context.object(),jint(m_id),url.object(),
        jint(rect.x()),jint(rect.y()),jint(rect.width()),jint(rect.height()));
#endif
}
