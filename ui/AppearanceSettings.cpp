#include "AppearanceSettings.h"
#include <QGuiApplication>
#include <QSettings>
#include <QCryptographicHash>
#ifdef Q_OS_ANDROID
#include <QJniObject>
#include <QJniEnvironment>
#endif
namespace {
QString layoutKey(const QString &id) {
    return "appearance/layout/" + QCryptographicHash::hash(id.toUtf8(), QCryptographicHash::Sha256).toHex();
}
}
AppearanceSettings::AppearanceSettings(QObject *parent) : QObject(parent) {
    QSettings settings;
    m_reduced = settings.value("appearance/reducedMotion", false).toBool();
    m_large = settings.value("appearance/largeText", false).toBool();
    m_decorations = settings.value("appearance/decorations", true).toBool();
    readSystemMotion();
    if (auto app = qobject_cast<QGuiApplication *>(QCoreApplication::instance()))
        connect(app, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState state) {
            if (state == Qt::ApplicationActive) readSystemMotion();
        });
}
void AppearanceSettings::readSystemMotion() {
    bool disabled = false;
#ifdef Q_OS_ANDROID
    const QJniObject context(QNativeInterface::QAndroidApplication::context().object());
    const auto resolver = context.callObjectMethod("getContentResolver", "()Landroid/content/ContentResolver;");
    for (const auto *key : {"animator_duration_scale", "transition_animation_scale"}) {
        const auto name = QJniObject::fromString(QString::fromLatin1(key));
        const auto scale = QJniObject::callStaticMethod<jfloat>("android/provider/Settings$Global", "getFloat",
            "(Landroid/content/ContentResolver;Ljava/lang/String;F)F", resolver.object(), name.object(), jfloat(1));
        QJniEnvironment env;
        if (env->ExceptionCheck()) env->ExceptionClear();
        else disabled = disabled || scale == 0;
    }
#endif
    if (m_system != disabled) { m_system = disabled; emit changed(); }
}
void AppearanceSettings::setReducedMotion(bool value) {
    if (m_reduced == value) return;
    m_reduced = value; QSettings().setValue("appearance/reducedMotion", value); emit changed();
}
void AppearanceSettings::setLargeText(bool value) {
    if (m_large == value) return;
    m_large = value; QSettings().setValue("appearance/largeText", value); emit changed();
}
void AppearanceSettings::setDecorations(bool value) {
    if (m_decorations == value) return;
    m_decorations = value; QSettings().setValue("appearance/decorations", value); emit changed();
}
QStringList AppearanceSettings::layoutForTerminal(const QString &id) const {
    return QSettings().value(layoutKey(id)).toStringList();
}
void AppearanceSettings::setTerminalLayout(const QString &id, const QStringList &keys) {
    if (id.isEmpty() || keys.size() > 32) return;
    QStringList unique;
    for (const auto &key : keys) if (!key.isEmpty() && !unique.contains(key)) unique << key;
    QSettings().setValue(layoutKey(id), unique); emit changed();
}

QVariantMap AppearanceSettings::commandPreferences(const QString &id) const
{
    return QSettings().value(layoutKey(id) + "/command-v1").toMap();
}

void AppearanceSettings::setCommandPreferences(const QString &id, const QVariantMap &values)
{
    if (id.isEmpty()) return;
    QVariantMap saved;
    for (const auto *field : {"widgets", "favorites", "quickLights"}) {
        if (!values.contains(field)) continue;
        const auto entries = values.value(field).toStringList();
        QStringList unique;
        for (const auto &entry : entries) {
            if (entry.size() > 160 || entry.isEmpty() || unique.contains(entry)) continue;
            unique << entry;
            if (unique.size() >= 24) break;
        }
        saved[field] = unique;
    }
    saved["room"] = values.value("room").toString().trimmed().left(60);
    const auto key = layoutKey(id) + "/command-v1";
    QSettings settings;
    if (settings.value(key).toMap() == saved) return;
    settings.setValue(key, saved);
    settings.sync();
    emit changed();
}
