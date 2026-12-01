#include "CoreClient.h"

#include <QDesktopServices>
#include <QJsonDocument>
#include <QJsonArray>
#include <QRegularExpression>
#ifdef Q_OS_ANDROID
#include <QCoreApplication>
#include <QJniObject>
#endif

void CoreClient::resetAdultBrowser()
{
    stop(m_adultRefresh);
    stop(m_adultLaunch);
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>("org/astra/terminal/AdultBrowser", "close", "()V");
#endif
    if (!m_adultEnabled && m_adultSites.isEmpty())
        return;
    m_adultEnabled = false;
    m_adultSites.clear();
    emit adultBrowserChanged();
}

void CoreClient::refreshAdultBrowser()
{
    if (!m_connected || m_adultRefresh)
        return;
    m_adultRefresh = send("/v1/adult/sites", {}, {}, 7000, 32 * 1024,
        [this](const QByteArray &body, const QString &error) {
            m_adultRefresh = nullptr;
            const auto sites = QJsonDocument::fromJson(body).object().value("sites");
            if (!error.isEmpty() || !sites.isArray()) {
                resetAdultBrowser();
                return;
            }
            const auto items = sites.toArray().toVariantList();
            if (!m_adultEnabled || items != m_adultSites) {
#ifdef Q_OS_ANDROID
                if (m_adultEnabled)
                    QJniObject::callStaticMethod<void>("org/astra/terminal/AdultBrowser", "close", "()V");
#endif
                m_adultEnabled = true;
                m_adultSites = items;
                emit adultBrowserChanged();
            }
        });
}

void CoreClient::openAdultSite(const QString &id, bool external)
{
    static const QRegularExpression identifier("^[a-z0-9-]{1,40}$");
    if (!m_connected || !m_adultEnabled || m_adultLaunch || !identifier.match(id).hasMatch())
        return;
    m_adultLaunch = send("/v1/adult/sites/" + id, {}, {}, 7000, 8192,
        [this, external](const QByteArray &body, const QString &error) {
            m_adultLaunch = nullptr;
            const QUrl url(QJsonDocument::fromJson(body).object().value("url").toString(), QUrl::StrictMode);
            if (!error.isEmpty() || !url.isValid() || url.scheme() != "https" || url.host().isEmpty() ||
                !url.userInfo().isEmpty() || url.hasQuery() || url.hasFragment() ||
                (url.port() != -1 && url.port() != 443)) {
                refreshAdultBrowser();
                emit adultBrowserError(error.isEmpty() ? tr("Website unavailable.") : error);
                return;
            }
#ifdef Q_OS_ANDROID
            if (!external) {
                const auto context = QNativeInterface::QAndroidApplication::context();
                const auto address = QJniObject::fromString(url.toString(QUrl::FullyEncoded));
                QJniObject::callStaticMethod<void>("org/astra/terminal/AdultBrowser", "open",
                    "(Landroid/content/Context;Ljava/lang/String;)V", context.object(), address.object());
                return;
            }
#endif
            if (!QDesktopServices::openUrl(url))
                emit adultBrowserError(tr("No external browser could open this website."));
        });
}

void CoreClient::openYouTube(const QString &target, bool external)
{
    const QString trimmed = target.trimmed();
    QUrl url;
    if (trimmed.isEmpty()) {
        url = QUrl(QStringLiteral("https://www.youtube.com/"));
    } else if (trimmed.startsWith(QStringLiteral("https://"))) {
        const QUrl candidate(trimmed, QUrl::StrictMode);
        const QString host = candidate.host().toLower();
        if (candidate.isValid() && (host == QStringLiteral("www.youtube.com") || host == QStringLiteral("m.youtube.com")
                || host == QStringLiteral("accounts.google.com"))) {
            url = candidate;
        }
    } else if (trimmed.startsWith(QChar('/'))) {
        url = QUrl(QStringLiteral("https://www.youtube.com") + trimmed);
    } else {
        url = QUrl(QStringLiteral("https://www.youtube.com/results?search_query=")
                   + QString::fromUtf8(QUrl::toPercentEncoding(trimmed)));
    }
    if (!url.isValid())
        url = QUrl(QStringLiteral("https://www.youtube.com/"));
#ifdef Q_OS_ANDROID
    if (!external) {
        const auto context = QNativeInterface::QAndroidApplication::context();
        const auto address = QJniObject::fromString(url.toString(QUrl::FullyEncoded));
        QJniObject::callStaticMethod<void>("org/astra/terminal/YouTubeBrowser", "open",
            "(Landroid/content/Context;Ljava/lang/String;)V", context.object(), address.object());
        return;
    }
#endif
    QDesktopServices::openUrl(url);
}
