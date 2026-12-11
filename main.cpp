#include <QDateTime>
#include <QGuiApplication>
#include <QEvent>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QTimer>

#ifdef Q_OS_ANDROID
#include <QJniEnvironment>
#include <QJniObject>
#endif

class TabletStatus final : public QObject
{
    Q_OBJECT
    Q_PROPERTY(int batteryPercent MEMBER m_percent NOTIFY batteryChanged)
    Q_PROPERTY(bool charging MEMBER m_charging NOTIFY batteryChanged)
    Q_PROPERTY(int thermalStatus MEMBER m_thermal NOTIFY thermalChanged)
    Q_PROPERTY(QString timeText MEMBER m_time NOTIFY clockChanged)
    Q_PROPERTY(QString dateText MEMBER m_date NOTIFY clockChanged)
    Q_PROPERTY(QString longClock MEMBER m_long NOTIFY clockChanged)

public:
    explicit TabletStatus(QObject *parent = nullptr) : QObject(parent)
    {
#ifdef Q_OS_ANDROID
        s_status = this;
        QJniEnvironment environment;
        environment.registerNativeMethods("org/astra/terminal/TabletStatus", {
            {"thermalChanged", "(I)V", reinterpret_cast<void *>(receiveThermal)},
            {"batteryChanged", "(IZ)V", reinterpret_cast<void *>(receiveBattery)},
            {"clockChanged", "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V",
             reinterpret_cast<void *>(receiveClock)},
        });
#else
        m_timer.setSingleShot(true);
        connect(&m_timer, &QTimer::timeout, this, &TabletStatus::refresh);
#endif
        connect(qGuiApp, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState state) {
            if (state == Qt::ApplicationActive)
                refresh();
        });
        qGuiApp->installEventFilter(this);
        refresh();
    }

    ~TabletStatus() override
    {
#ifdef Q_OS_ANDROID
        s_status = nullptr;
#endif
    }

    Q_INVOKABLE void configureDisplay(double brightness, bool awake)
    {
        m_brightness = brightness < 0 ? -1.0f : float(qBound(0.01, brightness, 1.0));
        m_awake = awake;
        applyDisplay();
    }

    Q_INVOKABLE void playTimerAlert()
    {
#ifdef Q_OS_ANDROID
        QJniObject::callStaticMethod<void>("org/astra/terminal/TabletStatus", "playTimerAlert", "()V");
#endif
    }

    Q_INVOKABLE void playRelayChime()
    {
#ifdef Q_OS_ANDROID
        QJniObject::callStaticMethod<void>("org/astra/terminal/TabletStatus", "playRelayChime", "()V");
#endif
    }

    Q_INVOKABLE void installOtaApk(const QString &url, const QString &expectedSha256)
    {
#ifdef Q_OS_ANDROID
        const QJniObject ctx = QNativeInterface::QAndroidApplication::context();
        const QJniObject jUrl = QJniObject::fromString(url);
        const QJniObject jSha = QJniObject::fromString(expectedSha256);
        QJniObject::callStaticMethod<void>(
            "org/astra/terminal/TabletStatus",
            "installOtaApk",
            "(Landroid/content/Context;Ljava/lang/String;Ljava/lang/String;)V",
            ctx.object<jobject>(),
            jUrl.object<jstring>(),
            jSha.object<jstring>());
#else
        Q_UNUSED(url)
        Q_UNUSED(expectedSha256)
#endif
    }

signals:
    void userActivity();
    void thermalChanged();
    void batteryChanged();
    void clockChanged();

protected:
    bool eventFilter(QObject *, QEvent *event) override
    {
        if (event->type() == QEvent::MouseButtonPress || event->type() == QEvent::TouchBegin ||
            event->type() == QEvent::KeyPress || event->type() == QEvent::Wheel)
            emit userActivity();
        return false;
    }

private:
    void applyDisplay()
    {
#ifdef Q_OS_ANDROID
        const auto context = QNativeInterface::QAndroidApplication::context();
        QJniObject::callStaticMethod<void>("org/astra/terminal/TabletStatus", "configure",
                                          "(Landroid/content/Context;FZ)V", context.object(),
                                          jfloat(m_brightness), jboolean(m_awake));
#endif
    }

    void refresh()
    {
        const auto now = QDateTime::currentDateTime();
        setClock(now.toString("h:mm AP"), now.toString("ddd · MMM dd").toUpper(),
                 now.toString("dddd, MMM d · h:mm AP"));
#ifdef Q_OS_ANDROID
        const auto context = QNativeInterface::QAndroidApplication::context();
        QJniObject::callStaticMethod<void>("org/astra/terminal/TabletStatus", "attach",
                                           "(Landroid/content/Context;)V", context.object());
        applyDisplay();
#else
        m_timer.start(60000 - now.time().second() * 1000 - now.time().msec());
#endif
    }

    void setClock(const QString &time, const QString &date, const QString &longText)
    {
        if (time == m_time && date == m_date && longText == m_long)
            return;
        m_time = time;
        m_date = date;
        m_long = longText;
        emit clockChanged();
    }

#ifdef Q_OS_ANDROID
    static void receiveThermal(JNIEnv *, jclass, jint severity)
    {
        QMetaObject::invokeMethod(qGuiApp, [severity] {
            if (s_status && s_status->m_thermal != severity) {
                s_status->m_thermal = severity;
                emit s_status->thermalChanged();
            }
        }, Qt::QueuedConnection);
    }

    static void receiveBattery(JNIEnv *, jclass, jint percent, jboolean charging)
    {
        QMetaObject::invokeMethod(qGuiApp, [percent, charging] {
            if (auto *status = s_status; status && (status->m_percent != percent || status->m_charging != bool(charging))) {
                status->m_percent = percent;
                status->m_charging = charging;
                emit status->batteryChanged();
            }
        }, Qt::QueuedConnection);
    }

    static void receiveClock(JNIEnv *, jclass, jstring time, jstring date, jstring clock)
    {
        QMetaObject::invokeMethod(qGuiApp, [timeText = QJniObject(time).toString(),
            dateText = QJniObject(date).toString(), longText = QJniObject(clock).toString()] {
            if (s_status)
                s_status->setClock(timeText, dateText, longText);
        }, Qt::QueuedConnection);
    }

    inline static TabletStatus *s_status = nullptr;
#else
    QTimer m_timer;
#endif
    float m_brightness = -1;
    bool m_awake = true;
    int m_thermal = -1;
    int m_percent = -1;
    bool m_charging = false;
    QString m_time;
    QString m_date;
    QString m_long;
};

int main(int argc, char *argv[])
{
    QGuiApplication app(argc, argv);

    QCoreApplication::setOrganizationName("ASTRA");
    QCoreApplication::setOrganizationDomain("astra.org");
    QCoreApplication::setApplicationName("ASTRA");
    QCoreApplication::setApplicationVersion(ASTRA_VERSION);

    TabletStatus status;
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("tabletStatus", &status);
    QObject::connect(
        &engine,
        &QQmlApplicationEngine::objectCreationFailed,
        &app,
        []() { QCoreApplication::exit(-1); },
        Qt::QueuedConnection);
    engine.loadFromModule("Astra", "Main");

    return QGuiApplication::exec();
}

#include "main.moc"
