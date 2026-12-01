#pragma once
#include <QObject>
#include <QStringList>
#include <QVariantMap>
#include <QtQml/qqmlregistration.h>

class AppearanceSettings : public QObject {
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON
    Q_PROPERTY(bool reducedMotion READ reducedMotion WRITE setReducedMotion NOTIFY changed)
    Q_PROPERTY(bool systemReducedMotion READ systemReducedMotion NOTIFY changed)
    Q_PROPERTY(bool largeText READ largeText WRITE setLargeText NOTIFY changed)
    Q_PROPERTY(bool decorations READ decorations WRITE setDecorations NOTIFY changed)
public:
    explicit AppearanceSettings(QObject *parent = nullptr);
    bool reducedMotion() const { return m_reduced; }
    bool systemReducedMotion() const { return m_system; }
    bool largeText() const { return m_large; }
    bool decorations() const { return m_decorations; }
    void setReducedMotion(bool value);
    void setLargeText(bool value);
    void setDecorations(bool value);
    Q_INVOKABLE QVariantMap commandPreferences(const QString &id) const;
    Q_INVOKABLE void setCommandPreferences(const QString &id, const QVariantMap &values);
    Q_INVOKABLE QStringList layoutForTerminal(const QString &id) const;
    Q_INVOKABLE void setTerminalLayout(const QString &id, const QStringList &keys);
signals:
    void changed();
private:
    void readSystemMotion();
    bool m_reduced = false, m_system = false, m_large = false, m_decorations = true;
};
