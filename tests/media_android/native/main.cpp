#include "MediaController.h"
#include <QGuiApplication>
#include <QWindow>
#include <QStandardPaths>
#include <QSaveFile>
#include <QDir>
#include <QJsonDocument>
#include <QJsonObject>

int main(int argc,char **argv) {
    QGuiApplication app(argc,argv);
    app.setOrganizationName("ASTRA isolated native media probe");
    app.setApplicationName("native-media-probe");
    QWindow window;window.resize(1280,800);window.show();
    CoreClient core;
    MediaController media;media.attach(&core);media.setVolume(0);
    QTimer timer;timer.setInterval(500);
    QObject::connect(&timer,&QTimer::timeout,&app,[&] {
        bool signal=false;for(const auto &bin:media.spectrum())signal|=bin.toDouble()>0;
        const bool passed=media.sampleRate()>0 && signal && media.position()>1200 && media.state()=="Playing";
        QJsonObject result{{"qt",qVersion()},{"state",media.state()},{"status",media.status()},
            {"sample_rate",media.sampleRate()},{"spectrum_bins",media.spectrum().size()},
            {"nonzero_decoded_signal",signal},{"position_ms",double(media.position())},{"passed",passed}};
        const auto path=QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
        QDir().mkpath(path);QSaveFile file(path+"/native-media-result.json");
        if(file.open(QIODevice::WriteOnly)){file.write(QJsonDocument(result).toJson());file.commit();}
        if(passed){timer.stop();media.pause();QTimer::singleShot(700,&app,&QCoreApplication::quit);}
    });
    QTimer::singleShot(1500,&app,[&] {
        core.configure("http://127.0.0.1:18767","Isolated test","Media","synthetic-media-test-token");
        media.play({{"id","jove-solar-2000"},{"engine","recording"},{"title","Actual archived NASA receiver audio / silent isolated test"}});
        timer.start();
    });
    QTimer::singleShot(45000,&app,&QCoreApplication::quit);
    return app.exec();
}
