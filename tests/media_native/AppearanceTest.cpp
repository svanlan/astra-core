#include "AppearanceSettings.h"
#include <QtTest>
#include <QSettings>
#include <QTemporaryDir>
class AppearanceTest : public QObject {
    Q_OBJECT
private slots:
    void persistenceAndTerminalIsolation() {
        QTemporaryDir directory;
        QCoreApplication::setOrganizationName("ASTRA isolated appearance tests");
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, directory.path());
        {
            AppearanceSettings original;
            original.setReducedMotion(true); original.setLargeText(true); original.setDecorations(false);
            original.setTerminalLayout("terminal-A", {"home", "ai", "home"});
        }
        QSettings().sync();
        AppearanceSettings restored;
        QVERIFY(restored.reducedMotion()); QVERIFY(restored.largeText()); QVERIFY(!restored.decorations());
        QCOMPARE(restored.layoutForTerminal("terminal-A"), QStringList({"home", "ai"}));
        QVERIFY(restored.layoutForTerminal("terminal-B").isEmpty());
        restored.setTerminalLayout("terminal-A", {});
        QVERIFY(restored.layoutForTerminal("terminal-A").isEmpty());
    }
};
QTEST_MAIN(AppearanceTest)
#include "AppearanceTest.moc"
