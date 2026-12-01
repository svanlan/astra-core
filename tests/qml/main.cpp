#include <QtQuickTest/quicktest.h>
#include <QQmlEngine>
#include <QQmlContext>
#include <QSettings>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QUrl>
#include <QTemporaryDir>
class Setup : public QObject {
    Q_OBJECT
    QTemporaryDir settings;
public slots:
    void applicationAvailable() {
        QCoreApplication::setOrganizationName("ASTRA isolated UI tests");
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, settings.path());
    }
    void qmlEngineAvailable(QQmlEngine *engine) {
        engine->rootContext()->setContextProperty("testArtifactDirectory", QStringLiteral(ASTRA_SOURCE_ROOT "/build"));
        QFile fixture(QStringLiteral(ASTRA_SOURCE_ROOT "/build/milestone7-provider-check/goes-east.json"));
        QVariantMap observation;
        QString imagePath;
        if (fixture.open(QIODevice::ReadOnly)) {
            observation = QJsonDocument::fromJson(fixture.readAll()).object().value("items").toArray().first().toObject().toVariantMap();
            observation.insert("stale", true);
            const auto path = QStringLiteral(ASTRA_SOURCE_ROOT "/build/milestone7-provider-check/media/") + observation.value("full").toString() + ".bin";
            if (QFile::exists(path)) imagePath = QUrl::fromLocalFile(path).toString();
        }
        engine->rootContext()->setContextProperty("visualObservation", observation);
        engine->rootContext()->setContextProperty("visualImagePath", imagePath);
    }
};
QUICK_TEST_MAIN_WITH_SETUP(astra_observatory, Setup)
#include "main.moc"
