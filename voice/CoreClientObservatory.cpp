#include "CoreClient.h"

#include <QBuffer>
#include <QCoreApplication>
#include <QDateTime>
#include <QFileInfo>
#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QImageReader>
#include <QJsonArray>
#include <QJsonDocument>
#include <QRegularExpression>
#include <QSaveFile>
#include <QStandardPaths>

namespace {
QString originKey(const QString &address)
{
    return QString::fromLatin1(QCryptographicHash::hash(address.toUtf8(), QCryptographicHash::Sha256).toHex());
}
}

QString CoreClient::observatoryCache() const
{
    return QStandardPaths::writableLocation(QStandardPaths::CacheLocation)
        + "/observatory/" + originKey(m_base.toString(QUrl::FullyEncoded));
}

void CoreClient::stopObservatory()
{
    stop(m_observatoryRequest);
    stop(m_cameraInventory);
    stop(m_continueRequest);
    m_continue.clear();
    emit continueWatchingChanged();
    m_cameras.clear();
    emit camerasChanged();
    stop(m_mediaRequest);
    stop(m_mediaAudio);
    for (auto &reply : m_observationImages)
        stop(reply);
    m_observationImages.clear();
    for (auto &reply : m_musicArtRequests)
        stop(reply);
    m_musicArtRequests.clear();
    m_musicArtQueue.clear();
}

void CoreClient::loadObservatoryCache()
{
    m_observatory.clear();
    m_mediaCatalog.clear();
    m_mediaStatus = tr("Refresh media sources to discover public players.");
    m_observationFavorites.clear();
    m_observatoryStatus = tr("Select Refresh to contact the observatory.");
    if (!m_base.isEmpty()) {
        QFile cache(observatoryCache() + "/catalog.json");
        if (cache.open(QIODevice::ReadOnly) && cache.size() <= 2 * 1024 * 1024) {
            m_observatory = QJsonDocument::fromJson(cache.readAll()).object().toVariantMap();
            if (!m_observatory.isEmpty()) {
                auto items = m_observatory.value("items").toList();
                for (auto &item : items) { auto row = item.toMap(); row.insert("stale", true); item = row; }
                m_observatory.insert("items", items);
                m_observatoryStatus = tr("Offline-capable terminal cache. Last fetched: %1")
                    .arg(m_observatory.value("fetched_at").toString());
            }
        }
        QFile media(observatoryCache() + "/media-catalog.json");
        if (media.open(QIODevice::ReadOnly) && media.size() <= 1024 * 1024) {
            m_mediaCatalog = QJsonDocument::fromJson(media.readAll()).object().toVariantMap();
            m_mediaCatalog.insert("cached", true);
            m_mediaStatus = tr("Cached media source metadata; playback availability must be checked.");
        }
        m_observationFavorites = QJsonDocument::fromJson(m_settings.value(
            "observatory/" + originKey(m_base.toString(QUrl::FullyEncoded)) + "/favorites").toByteArray()).array().toVariantList();
    }
    emit observatoryChanged();
    emit mediaChanged();
}

void CoreClient::watchObservatory(bool active)
{
    m_observatoryVisible = active;
    if (active) {
        m_observatoryPoll.start();
        refreshObservatory();
    } else {
        m_observatoryPoll.stop();
        stop(m_observatoryRequest); // A shared media session may still be preparing loop images.
    }
}

void CoreClient::refreshObservatory()
{
    if (m_observatoryRequest || m_base.isEmpty() || m_credentialsBlocked)
        return;
    m_observatoryStatus = tr("Fetching provider metadata. Cached images remain available…");
    m_observatoryRequest = send("/v1/observatory/catalog", {}, {}, 65000, 2 * 1024 * 1024,
        [this](const QByteArray &body, const QString &error) {
        m_observatoryRequest = nullptr;
        const auto data = QJsonDocument::fromJson(body).object();
        if (!error.isEmpty() || !data.value("items").isArray() || !data.value("sources").isArray()) {
            auto items = m_observatory.value("items").toList();
            for (auto &item : items) { auto row = item.toMap(); row.insert("stale", true); item = row; }
            m_observatory.insert("items", items);
            m_observatoryStatus = tr("%1 Cached observations remain available; observation times may be old.")
                .arg(error.isEmpty() ? tr("Invalid observatory response.") : error);
        } else {
            m_observatory = data.toVariantMap();
            m_observatoryStatus = tr("Core catalog received: %1. Check each source for delays or cached data.")
                .arg(data.value("fetched_at").toString());
            QDir().mkpath(observatoryCache());
            QSaveFile cache(observatoryCache() + "/catalog.json");
            if (cache.open(QIODevice::WriteOnly)) {
                cache.write(body);
                if (!cache.commit())
                    m_observatoryStatus += tr(" Terminal metadata cache could not be saved.");
            } else {
                m_observatoryStatus += tr(" Terminal metadata cache could not be saved.");
            }
        }
        emit observatoryChanged();
    });
    emit observatoryChanged();
}

QString CoreClient::observationImage(const QString &key, bool force)
{
    static const QRegularExpression valid("^[a-f0-9]{64}$");
    if (!valid.match(key).hasMatch() || m_base.isEmpty())
        return {};
    const QString file = observatoryCache() + "/" + key + ".img";
    if (force)
        QFile::remove(file); // Explicit image retry, never a credential-store operation.
    if (QFile::exists(file)) {
        QImageReader cached(file);
        if (cached.canRead())
            return QUrl::fromLocalFile(file).toString();
        QFile::remove(file); // Public imagery only; discard a damaged cache entry and retry.
    }
    if (m_observationImages.contains(key) || m_credentialsBlocked)
        return {};
    if (m_observationImages.size() >= 8) {
        emit observationImageReady(key, {}, tr("Image queue is busy. Retry after other images finish loading."));
        return {};
    }
    // Public image bytes only. Authentication stays inside send(), scoped to the Core origin.
    m_observationImages.insert(key, send("/v1/observatory/media/" + key, {}, {}, 45000, 12 * 1024 * 1024,
        [this, key, file](const QByteArray &body, const QString &error) {
        m_observationImages.remove(key);
        if (!error.isEmpty()) {
            emit observationImageReady(key, {}, error);
            return;
        }
        QBuffer buffer;
        buffer.setData(body);
        buffer.open(QIODevice::ReadOnly);
        QImageReader reader(&buffer);
        const QSize size = reader.size();
        if (!size.isValid() || size.width() > 8192 || size.height() > 8192
                || qint64(size.width()) * size.height() > 16 * 1024 * 1024) {
            emit observationImageReady(key, {}, tr("Unsupported image format or dimensions."));
            return;
        }
        QDir().mkpath(observatoryCache());
        QSaveFile output(file);
        if (!output.open(QIODevice::WriteOnly) || output.write(body) != body.size() || !output.commit()) {
            emit observationImageReady(key, {}, tr("Could not cache image on this terminal."));
            return;
        }
        auto files = QDir(observatoryCache()).entryInfoList({"*.img"}, QDir::Files, QDir::Time);
        qint64 total = 0;
        for (qsizetype index = 0; index < files.size(); ++index) {
            total += files[index].size();
            if (total > 96 * 1024 * 1024 || index >= 256)
                QFile::remove(files[index].absoluteFilePath());
        }
        emit observationImageReady(key, QUrl::fromLocalFile(file).toString(), {});
    }));
    return {};
}

void CoreClient::favoriteObservation(const QVariantMap &item)
{
    const auto id = item.value("id").toString();
    if (id.isEmpty() || id.size() > 512 || m_base.isEmpty())
        return;
    bool removed = false;
    for (qsizetype i = 0; i < m_observationFavorites.size(); ++i) {
        if (m_observationFavorites[i].toMap().value("id").toString() == id) {
            m_observationFavorites.removeAt(i);
            removed = true;
            break;
        }
    }
    if (!removed) {
        if (m_observationFavorites.size() >= 100) {
            m_observatoryStatus = tr("Favorites are full (100). Remove one before saving another observation.");
            emit observatoryChanged();
            return;
        }
        m_observationFavorites.prepend(item);
    }
    m_settings.setValue("observatory/" + originKey(m_base.toString(QUrl::FullyEncoded)) + "/favorites",
                        QJsonDocument(QJsonArray::fromVariantList(m_observationFavorites)).toJson(QJsonDocument::Compact));
    m_settings.sync();
    emit observatoryChanged();
}

void CoreClient::refreshMedia()
{
    if (m_mediaRequest || m_base.isEmpty() || m_credentialsBlocked)
        return;
    m_mediaStatus = tr("Discovering authorized public media sources…");
    m_mediaRequest = send("/v1/media/catalog", {}, {}, 65000, 1024 * 1024,
        [this](const QByteArray &body, const QString &error) {
        m_mediaRequest = nullptr;
        const auto data = QJsonDocument::fromJson(body).object();
        if (!error.isEmpty() || !data.value("sources").isArray()) {
            m_mediaCatalog.insert("cached", true);
            m_mediaStatus = error.isEmpty() ? tr("Invalid media catalog. Cached public sources remain available.") : error;
        } else {
            m_mediaCatalog = data.toVariantMap();
            m_mediaStatus = tr("Source metadata checked: %1. Playback status comes from the actual player.")
                .arg(data.value("checked_at").toString());
            QDir().mkpath(observatoryCache());
            QSaveFile file(observatoryCache() + "/media-catalog.json");
            if (file.open(QIODevice::WriteOnly)) { file.write(body); file.commit(); }
        }
        emit mediaChanged();
    });
    emit mediaChanged();
}

void CoreClient::prepareMediaAudio(const QString &source, bool force)
{
    static const QRegularExpression valid("^jove-(jupiter-samples|solar-2000)$");
    if (!valid.match(source).hasMatch() || m_base.isEmpty()) {
        emit mediaAudioReady(source, {}, tr("Unknown recording."));
        return;
    }
    stop(m_mediaAudio);
    const auto path = observatoryCache() + "/" + source + ".mp3";
    if (force) QFile::remove(path); // Only the fixed public NASA recording cache.
    if (QFile::exists(path) && QFileInfo(path).size() > 0) {
        QTimer::singleShot(0, this, [this, source, path] { emit mediaAudioReady(source, QUrl::fromLocalFile(path).toString(), {}); });
        return;
    }
    m_mediaAudio = send("/v1/media/audio/" + source, {}, {}, 45000, 16 * 1024 * 1024,
        [this, source, path](const QByteArray &body, const QString &error) {
        m_mediaAudio = nullptr;
        if (!error.isEmpty() || !(body.startsWith("ID3") || body.startsWith("\xff"))) {
            emit mediaAudioReady(source, {}, error.isEmpty() ? tr("Invalid archive audio.") : error);
            return;
        }
        QDir().mkpath(observatoryCache());
        QSaveFile file(path);
        if (!file.open(QIODevice::WriteOnly) || file.write(body) != body.size() || !file.commit()) {
            emit mediaAudioReady(source, {}, tr("Could not cache public recording."));
            return;
        }
        emit mediaAudioReady(source, QUrl::fromLocalFile(path).toString(), {});
    });
}

void CoreClient::fetchCinema(const QString &path)
{
    static const QRegularExpression route("^/v1/media/plex(?:/channels|/browse/(?:library|children|recent|picks)/[0-9]{1,12}/[0-9]{1,9}|/(?:details|playback-context|episodes)/[0-9]{1,12})?$");
    if (!route.match(path).hasMatch() || !connected()) {
        emit cinemaPageReady(path, {{"status", "unavailable"}});
        return;
    }
    const auto origin = address();
    send(path, {}, {}, 15000, path.endsWith("/channels") ? 12 * 1024 * 1024 : 256 * 1024, [this, path, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit cinemaPageReady(path, error.isEmpty() ? QJsonDocument::fromJson(body).object().toVariantMap()
                                                   : QVariantMap{{"status", "unavailable"}});
    });
}

void CoreClient::fetchCinemaArtwork(const QString &path)
{
    static const QRegularExpression route("^/v1/media/plex/artwork/(?:(?:people/)?[0-9]+/(?:thumb|art)(?:/[0-9]+)?|portrait/[a-f0-9]/people/[a-f0-9]{32}\\.jpg)$");
    if (!route.match(path).hasMatch() || !connected()) return;

    const auto origin = address();
    const auto cacheRoot = QStandardPaths::writableLocation(QStandardPaths::CacheLocation);
    if (cacheRoot.isEmpty()) return;
    const bool backdrop = path.contains("/art/") || path.endsWith("/art");
    const QSize size = backdrop ? QSize(832, 468) : QSize(320, 480);
    const bool versioned = !path.endsWith("/thumb") && !path.endsWith("/art");
    const auto directory = cacheRoot + "/cinema-v1";
    const auto key = originKey(origin + path + QString::number(size.width()) + "x" + QString::number(size.height()));
    const auto filename = directory + "/" + key + ".jpg";

    if (const auto *cached = m_cinemaArtworkPaths.object(key); cached) {
        const QFileInfo file(filename);
        if (file.exists() && (versioned || file.lastModified().secsTo(QDateTime::currentDateTime()) < 86400)) {
            QMetaObject::invokeMethod(this, [this, path, origin, url = *cached] {
                if (connected() && address() == origin) emit cinemaArtworkReady(path, url);
            }, Qt::QueuedConnection);
            return;
        }
    }
    if (m_cinemaArtworkPending.contains(key)) return;
    m_cinemaArtworkPending.insert(key);
    m_cinemaArtworkWorker.setMaxThreadCount(1);

    const QPointer<CoreClient> client(this);
    auto ready = [client, path, key, origin, filename](bool stored) {
        if (!client) return;
        client->m_cinemaArtworkPending.remove(key);
        if (!stored || client->address() != origin) return;
        const auto url = QUrl::fromLocalFile(filename).toString();
        client->m_cinemaArtworkPaths.insert(key, new QString(url));
        emit client->cinemaArtworkReady(path, url);
    };

    m_cinemaArtworkWorker.start([client, path, origin, directory, filename, size, versioned, ready] {
        QFile cached(filename);
        const bool fresh = QFileInfo(cached).size() > 0 &&
            (versioned || QFileInfo(cached).lastModified().secsTo(QDateTime::currentDateTime()) < 86400);
        if (fresh && versioned && cached.open(QIODevice::ReadWrite))
            cached.setFileTime(QDateTime::currentDateTime(), QFileDevice::FileModificationTime);

        QMetaObject::invokeMethod(QCoreApplication::instance(), [client, path, origin, directory,
                                   filename, size, ready, fresh] {
            if (!client || client->address() != origin || !client->connected()) {
                ready(false);
                return;
            }
            if (fresh) {
                ready(true);
                return;
            }
            client->send(path, {}, {}, 15000, 5 * 1024 * 1024,
                         [client, directory, filename, size, ready](const QByteArray &body, const QString &error) {
                if (!client || !error.isEmpty()) {
                    ready(false);
                    return;
                }
                client->m_cinemaArtworkWorker.start([body, directory, filename, size, ready] {
                    QBuffer input;
                    input.setData(body);
                    input.open(QIODevice::ReadOnly);
                    QImageReader reader(&input);
                    const auto dimensions = reader.size();
                    bool stored = false;
                    if (dimensions.isValid() && dimensions.width() <= 5000 && dimensions.height() <= 5000 &&
                        QDir().mkpath(directory)) {
                        reader.setScaledSize(dimensions.scaled(size, Qt::KeepAspectRatio));
                        const auto image = reader.read();
                        QSaveFile output(filename);
                        stored = !image.isNull() && output.open(QIODevice::WriteOnly) &&
                                 image.save(&output, "JPEG", 86) && output.commit();
                    }
                    if (stored) {
                        const auto files = QDir(directory).entryInfoList({"*.jpg"}, QDir::Files, QDir::Time);
                        qint64 bytes = 0;
                        int count = 0;
                        for (const auto &file : files) {
                            bytes += file.size();
                            if (++count > 768 || bytes > 96 * 1024 * 1024)
                                QFile::remove(file.absoluteFilePath());
                        }
                    }
                    QMetaObject::invokeMethod(QCoreApplication::instance(), [ready, stored] { ready(stored); },
                                              Qt::QueuedConnection);
                });
            });
        }, Qt::QueuedConnection);
    });
}

void CoreClient::fetchPrivateImage(const QString &path, std::function<void(const QString &)> ready)
{
    const auto origin = address();
    send(path, {}, {}, 15000, 5 * 1024 * 1024, [this, ready, origin, path](const QByteArray &body, const QString &error) {
        if (origin != address() || !error.isEmpty()) return;
        QBuffer input;
        input.setData(body);
        input.open(QIODevice::ReadOnly);
        QImageReader reader(&input);
        const auto dimensions = reader.size();
        if (!dimensions.isValid() || dimensions.width() > 5000 || dimensions.height() > 5000) return;
        reader.setScaledSize(dimensions.scaled((path.contains("/art/") || path.endsWith("/art")) ? QSize(832, 468) : QSize(320, 480), Qt::KeepAspectRatio));
        const auto image = reader.read();
        QByteArray thumbnail;
        QBuffer output(&thumbnail);
        output.open(QIODevice::WriteOnly);
        if (!image.isNull() && image.save(&output, "JPEG"))
            ready("data:image/jpeg;base64," + QString::fromLatin1(thumbnail.toBase64()));
    });
}

void CoreClient::prepareCinemaPlayback(const QString &identifier)
{
    static const QRegularExpression id("^[0-9]{1,12}$");
    static const QRegularExpression ticket("^/v1/media/plex/stream/[A-Za-z0-9_-]{32}$");
    if (!connected() || !id.match(identifier).hasMatch()) {
        emit cinemaPlaybackReady(identifier, QUrl{});
        return;
    }
    const auto origin = m_base;
    send("/v1/media/plex/play/" + identifier, "{}", "application/json", 15000, 8192,
         [this, identifier, origin](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        const auto path = QJsonDocument::fromJson(body).object().value("path").toString();
        QUrl url;
        if (error.isEmpty() && ticket.match(path).hasMatch()) {
            url = origin;
            url.setPath(path);
        }
        emit cinemaPlaybackReady(identifier, url);
    });
}

void CoreClient::searchCinema(const QString &title, int offset, const QString &requestKey)
{
    if (!connected() || title.isEmpty() || title.size() > 100 || offset < 0) {
        emit cinemaPageReady(requestKey, {{"status", "unavailable"}});
        return;
    }
    const auto origin = address();
    const auto payload = QJsonDocument(QJsonObject{{"title", title}, {"offset", offset}}).toJson(QJsonDocument::Compact);
    send("/v1/media/plex/search", payload, "application/json", 15000, 1024 * 1024,
         [this, requestKey, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit cinemaPageReady(requestKey, error.isEmpty() ? QJsonDocument::fromJson(body).object().toVariantMap()
                                                        : QVariantMap{{"status", "unavailable"}});
    });
}

QString CoreClient::homeCamera() const
{
    return m_settings.value("camera/" + originKey(address()) + "/home").toString();
}

void CoreClient::setHomeCamera(const QString &entity)
{
    m_settings.setValue("camera/" + originKey(address()) + "/home", entity);
    emit camerasChanged();
}

void CoreClient::refreshCameras()
{
    if (!connected() || m_cameraInventory) return;
    const auto origin = m_base;
    const auto selected = monitoredCamera();
    m_cameraInventory = send("/v1/cameras", {}, {}, 15000, 128 * 1024,
        [this, origin, selected](const QByteArray &body, const QString &error) {
            m_cameraInventory = nullptr;
            if (origin != m_base || !connected()) return;
            m_cameras = error.isEmpty() ? QJsonDocument::fromJson(body).object().toVariantMap()
                                        : QVariantMap{{"error", tr("Could not load Home Assistant cameras.")}};
            if (error.isEmpty() && selected == monitoredCamera()) captureCameraHealth();
            emit camerasChanged();
        });
}

void CoreClient::fetchCameraSnapshot(const QString &entity)
{
    static const QRegularExpression id("^camera\\.[a-z0-9_]{1,200}$");
    if (!connected() || !id.match(entity).hasMatch()) return;
    fetchPrivateImage("/v1/cameras/snapshot/" + entity,
                      [this, entity](const QString &url) { emit cameraSnapshotReady(entity, url); });
}

quint64 CoreClient::prepareCamera(const QString &entity)
{
    static const QRegularExpression id("^camera\\.[a-z0-9_]{1,200}$");
    static const QRegularExpression route("^/v1/cameras/hls/[A-Za-z0-9_-]{32}/(?:master_)?playlist\\.m3u8$");
    if (!connected() || !id.match(entity).hasMatch()) return 0;
    const auto requestId = ++m_cameraPlaybackRequest;
    const auto origin = m_base;
    send("/v1/cameras/play/" + entity, "{}", "application/json", 22000, 8192,
         [this, entity, origin, requestId](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        const auto path = QJsonDocument::fromJson(body).object().value("path").toString();
        QUrl url;
        if (error.isEmpty() && route.match(path).hasMatch()) {
            url = origin;
            url.setPath(path);
        }
        emit cameraReady(requestId, entity, url);
    });
    return requestId;
}

QString CoreClient::featuredMode() const
{
    return m_settings.value("dashboard/featured", "plex").toString();
}

void CoreClient::setFeaturedMode(const QString &mode)
{
    if (mode != "plex" && mode != "camera" && mode != "home") return;
    m_settings.setValue("dashboard/featured", mode);
    emit camerasChanged();
}

void CoreClient::refreshContinueWatching()
{
    if (!connected() || m_continueRequest) return;
    m_continueRequest = send("/v1/media/plex/continue", {}, {}, 12000, 32768,
        [this](const QByteArray &body, const QString &error) {
            m_continueRequest = nullptr;
            m_continue = error.isEmpty() ? QJsonDocument::fromJson(body).object().toVariantMap()
                                          : QVariantMap{{"status", "unavailable"}};
            emit continueWatchingChanged();
        });
}

void CoreClient::reportCinemaProgress(const QUrl &source, int position, int duration, const QString &state)
{
    static const QRegularExpression route("^/v1/media/plex/stream/([A-Za-z0-9_-]{32})$");
    const auto match = route.match(source.path());
    if (!connected() || source.adjusted(QUrl::RemovePath) != m_base.adjusted(QUrl::RemovePath) ||
        !match.hasMatch() || duration <= 0 || position < 0) return;
    const auto payload = QJsonDocument(QJsonObject{{"position", position}, {"duration", duration}, {"state", state}})
                         .toJson(QJsonDocument::Compact);
    send("/v1/media/plex/progress/" + match.captured(1), payload, "application/json", 6000, 8192,
         [](const QByteArray &, const QString &) {});
}

void CoreClient::fetchDownloads()
{
    if (!connected()) {
        emit downloadsReady({{"status", "unavailable"}, {"message", tr("ASTRA Core offline.")}});
        return;
    }
    const auto origin = address();
    send("/v1/downloads/status", {}, {}, 12000, 1024 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit downloadsReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}});
    });
}

void CoreClient::controlTorrent(const QString &hash, const QString &action)
{
    static const QRegularExpression validHash("^[a-fA-F0-9]{32,64}$");
    if (!connected() || !validHash.match(hash).hasMatch()
            || !(action == "pause" || action == "resume" || action == "start" || action == "stop" || action == "recheck")) {
        emit downloadActionReady(false, tr("Invalid transfer request."));
        return;
    }
    const auto origin = address();
    send("/v1/downloads/torrent/" + hash + "/" + action, "{}", "application/json", 12000, 8192,
         [this, origin, action](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        const auto obj = QJsonDocument::fromJson(body).object();
        const bool ok = error.isEmpty() && obj.value("ok").toBool();
        emit downloadActionReady(ok, ok ? tr("Transfer updated.") : (obj.value("message").toString().isEmpty() ? error : obj.value("message").toString()));
        if (ok) fetchDownloads();
    });
}

void CoreClient::fetchDownloadOptions(const QString &service)
{
    if (!connected() || (service != "radarr" && service != "sonarr")) return;
    const auto origin = address();
    send("/v1/downloads/" + service + "/options", {}, {}, 12000, 128 * 1024,
         [this, service, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit downloadOptionsReady(service, error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}});
    });
}

void CoreClient::lookupDownloadMedia(const QString &service, const QString &query)
{
    if (!connected() || (service != "radarr" && service != "sonarr")) return;
    const auto trimmed = query.trimmed();
    if (trimmed.isEmpty()) {
        emit downloadLookupReady(service, {{"status", "ok"}, {"items", QVariantList{}}});
        return;
    }
    const auto origin = address();
    const auto encoded = QString::fromUtf8(QUrl::toPercentEncoding(trimmed));
    send("/v1/downloads/" + service + "/lookup?q=" + encoded, {}, {}, 15000, 1024 * 1024,
         [this, service, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit downloadLookupReady(service, error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}});
    });
}

void CoreClient::addDownloadMedia(const QString &service, const QVariantMap &payload)
{
    if (!connected() || (service != "radarr" && service != "sonarr")) return;
    const auto origin = address();
    const auto body = QJsonDocument::fromVariant(payload).toJson(QJsonDocument::Compact);
    send("/v1/downloads/" + service + "/add", body, "application/json", 20000, 16384,
         [this, origin](const QByteArray &reply, const QString &error) {
        if (origin != address()) return;
        const auto obj = QJsonDocument::fromJson(reply).object();
        const bool ok = error.isEmpty() && obj.value("ok").toBool();
        emit downloadActionReady(ok, obj.value("message").toString().isEmpty() ? error : obj.value("message").toString());
    });
}

QString CoreClient::clearLocalCaches()
{
    const auto cacheRoot = QStandardPaths::writableLocation(QStandardPaths::CacheLocation);
    if (cacheRoot.isEmpty()) return tr("Cache path unavailable.");
    qint64 bytes = 0;
    int removed = 0;
    for (const QString &sub : {QString("cinema-v1"), QString("observatory"), QString("music-art")}) {
        QDir dir(cacheRoot + "/" + sub);
        if (!dir.exists()) continue;
        for (const QFileInfo &info : dir.entryInfoList(QDir::Files | QDir::NoDotAndDotDot | QDir::Dirs)) {
            if (info.isDir()) {
                QDir subDir(info.absoluteFilePath());
                for (const QFileInfo &subInfo : subDir.entryInfoList(QDir::Files)) {
                    bytes += subInfo.size();
                    if (QFile::remove(subInfo.absoluteFilePath())) ++removed;
                }
            } else {
                bytes += info.size();
                if (QFile::remove(info.absoluteFilePath())) ++removed;
            }
        }
    }
    m_cinemaArtworkPaths.clear();
    const double mb = bytes / (1024.0 * 1024.0);
    return tr("Cleared %1 cached files (%2 MB).").arg(removed).arg(mb, 0, 'f', 1);
}

void CoreClient::fetchMusicStatus()
{
    if (!connected()) {
        emit musicStatusReady({{"status", "offline"}, {"message", tr("ASTRA Core offline.")}, {"players", QVariantList{}}});
        return;
    }
    const auto origin = address();
    send("/v1/music/status", {}, {}, 15000, 512 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit musicStatusReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}, {"players", QVariantList{}}});
    });
}

void CoreClient::syncMusic()
{
    if (!connected()) {
        emit musicSyncReady(false, tr("ASTRA Core offline."));
        return;
    }
    const auto origin = address();
    send("/v1/music/sync", "{}", "application/json", 20000, 16384,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        const auto obj = QJsonDocument::fromJson(body).object();
        const bool ok = error.isEmpty() && obj.value("ok").toBool();
        const QString msg = obj.value("message").toString().isEmpty()
            ? (ok ? tr("Music Assistant sync started.") : error)
            : obj.value("message").toString();
        emit musicSyncReady(ok, msg);
        if (ok) {
            fetchMusicStatus();
            QTimer::singleShot(4000, this, [this, origin] {
                if (connected() && address() == origin) fetchMusicStatus();
            });
        }
    });
}

void CoreClient::searchMusic(const QString &query)
{
    if (!connected()) {
        emit musicSearchReady({{"status", "offline"}, {"message", tr("ASTRA Core offline.")}, {"items", QVariantList{}}});
        return;
    }
    const auto trimmed = query.trimmed();
    if (trimmed.isEmpty()) {
        emit musicSearchReady({{"status", "connected"}, {"items", QVariantList{}}});
        return;
    }
    const auto origin = address();
    const auto encoded = QString::fromUtf8(QUrl::toPercentEncoding(trimmed));
    send("/v1/music/search?q=" + encoded, {}, {}, 15000, 1024 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit musicSearchReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}, {"items", QVariantList{}}});
    });
}

void CoreClient::fetchMusicPlaylist(const QString &uri, const QString &mediaType)
{
    if (!connected() || uri.trimmed().isEmpty()) {
        emit musicPlaylistReady({{"status", "unavailable"}, {"tracks", QVariantList{}}});
        return;
    }
    const auto origin = address();
    const auto encodedUri = QString::fromUtf8(QUrl::toPercentEncoding(uri.trimmed()));
    const auto encodedType = QString::fromUtf8(QUrl::toPercentEncoding(mediaType.trimmed().isEmpty() ? QStringLiteral("playlist") : mediaType.trimmed()));
    send("/v1/music/playlist?uri=" + encodedUri + "&media_type=" + encodedType, {}, {}, 20000, 1024 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit musicPlaylistReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}, {"tracks", QVariantList{}}});
    });
}

void CoreClient::playMusic(const QString &uri, const QString &title, const QString &artist, const QString &playerId, bool shuffle, int startIndex)
{
    if (!connected()) return;
    const auto origin = m_base;
    const auto payload = QJsonDocument(QJsonObject{
        {"uri", uri}, {"title", title}, {"artist", artist},
        {"player_id", playerId.isEmpty() ? QStringLiteral("tablet") : playerId},
        {"shuffle", shuffle}, {"start_index", qMax(0, startIndex)}
    }).toJson(QJsonDocument::Compact);
    send("/v1/music/play", payload, "application/json", 20000, 262144,
         [this, origin, uri](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        auto map = QJsonDocument::fromJson(body).object().toVariantMap();
        if (!error.isEmpty()) {
            map.insert("ok", false);
            if (map.value("message").toString().isEmpty()) map.insert("message", error);
        } else if (map.value("mode").toString() == "tablet") {
            QUrl streamUrl = origin;
            streamUrl.setPath(map.value("path").toString());
            map.insert("stream_url", streamUrl.toString());
            map.insert("uri", uri);
        } else if (map.value("mode").toString() == "playlist_tablet") {
            QVariantList tracks = map.value("tracks").toList();
            for (int i = 0; i < tracks.size(); ++i) {
                QVariantMap t = tracks[i].toMap();
                const QString path = t.value("path").toString();
                if (!path.isEmpty()) {
                    QUrl streamUrl = origin;
                    streamUrl.setPath(path);
                    t.insert("stream_url", streamUrl.toString());
                }
                tracks[i] = t;
            }
            map.insert("tracks", tracks);
        }
        emit musicPlayReady(map);
    });
}

void CoreClient::prepareMusicStream(const QString &uri, const QString &title, const QString &artist)
{
    if (!connected() || uri.trimmed().isEmpty()) {
        emit musicStreamReady(uri, {}, tr("ASTRA Core offline."));
        return;
    }
    const auto origin = m_base;
    const auto payload = QJsonDocument(QJsonObject{
        {"uri", uri.trimmed()}, {"title", title}, {"artist", artist}, {"player_id", QStringLiteral("tablet")}
    }).toJson(QJsonDocument::Compact);
    send("/v1/music/ticket", payload, "application/json", 15000, 16384,
         [this, origin, uri](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        const auto obj = QJsonDocument::fromJson(body).object();
        if (!error.isEmpty() || !obj.value("ok").toBool() || obj.value("path").toString().isEmpty()) {
            const QString msg = obj.value("message").toString().isEmpty() ? (error.isEmpty() ? tr("Could not prepare audio stream.") : error) : obj.value("message").toString();
            emit musicStreamReady(uri, {}, msg);
            return;
        }
        QUrl streamUrl = origin;
        streamUrl.setPath(obj.value("path").toString());
        emit musicStreamReady(uri, streamUrl.toString(), {});
    });
}

void CoreClient::controlMusicPlayer(const QString &playerId, const QString &command, int volumeLevel)
{
    if (!connected() || playerId.isEmpty() || playerId == "tablet") return;
    const auto origin = address();
    QJsonObject obj{{"player_id", playerId}, {"command", command}};
    if (volumeLevel >= 0) obj.insert("volume_level", volumeLevel);
    send("/v1/music/control", QJsonDocument(obj).toJson(QJsonDocument::Compact), "application/json", 10000, 8192,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        const auto obj = QJsonDocument::fromJson(body).object();
        const bool ok = error.isEmpty() && obj.value("ok").toBool();
        emit musicControlReady(ok, ok ? QString() : (obj.value("message").toString().isEmpty() ? error : obj.value("message").toString()));
        if (ok) fetchMusicStatus();
    });
}

void CoreClient::fetchLovelineStatus()
{
    if (!connected()) {
        emit lovelineStatusReady({{"status", "offline"}, {"error", tr("ASTRA Core offline.")}});
        return;
    }
    const auto origin = address();
    send("/v1/music/loveline/status", {}, {}, 10000, 65536,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit lovelineStatusReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"error", error}});
    });
}

void CoreClient::playLoveline(double offsetSeconds)
{
    if (!connected()) return;
    const auto origin = m_base;
    const auto payload = QJsonDocument(QJsonObject{
        {"offset_seconds", qBound(0.0, offsetSeconds, 3600.0)}
    }).toJson(QJsonDocument::Compact);
    send("/v1/music/loveline/play", payload, "application/json", 15000, 65536,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        auto map = QJsonDocument::fromJson(body).object().toVariantMap();
        if (!error.isEmpty()) {
            map.insert("ok", false);
            if (map.value("message").toString().isEmpty()) map.insert("message", error);
        } else if (!map.value("path").toString().isEmpty()) {
            QUrl streamUrl = origin;
            streamUrl.setPath(map.value("path").toString());
            map.insert("stream_url", streamUrl.toString());
        }
        emit lovelinePlayReady(map);
    });
}

QString CoreClient::musicArtwork(const QString &key, bool force)
{
    static const QRegularExpression valid("^[a-f0-9]{64}$");
    if (!valid.match(key).hasMatch() || m_base.isEmpty())
        return {};
    const QString dirPath = QStandardPaths::writableLocation(QStandardPaths::CacheLocation)
        + "/music-art/" + originKey(m_base.toString(QUrl::FullyEncoded));
    const QString file = dirPath + "/" + key + ".img";
    if (force)
        QFile::remove(file);
    if (QFile::exists(file)) {
        QImageReader cached(file);
        if (cached.canRead())
            return QUrl::fromLocalFile(file).toString();
        QFile::remove(file);
    }
    if (m_musicArtRequests.contains(key) || m_musicArtQueue.contains(key) || m_credentialsBlocked)
        return {};
    m_musicArtQueue.append(key);
    startNextMusicArt();
    return {};
}

void CoreClient::startNextMusicArt()
{
    if (m_base.isEmpty() || m_credentialsBlocked)
        return;
    const QString dirPath = QStandardPaths::writableLocation(QStandardPaths::CacheLocation)
        + "/music-art/" + originKey(m_base.toString(QUrl::FullyEncoded));
    while (m_musicArtRequests.size() < 6 && !m_musicArtQueue.isEmpty()) {
        const QString key = m_musicArtQueue.takeFirst();
        const QString file = dirPath + "/" + key + ".img";
        if (QFile::exists(file)) {
            QImageReader cached(file);
            if (cached.canRead()) {
                emit musicArtworkReady(key, QUrl::fromLocalFile(file).toString());
                continue;
            }
            QFile::remove(file);
        }
        if (m_musicArtRequests.contains(key))
            continue;
        m_musicArtRequests.insert(key, send("/v1/music/art/" + key, {}, {}, 20000, 8 * 1024 * 1024,
            [this, key, dirPath, file](const QByteArray &body, const QString &error) {
            m_musicArtRequests.remove(key);
            if (error.isEmpty()) {
                QBuffer buffer;
                buffer.setData(body);
                buffer.open(QIODevice::ReadOnly);
                QImageReader reader(&buffer);
                const QSize size = reader.size();
                if (size.isValid() && size.width() <= 4096 && size.height() <= 4096 && QDir().mkpath(dirPath)) {
                    QSaveFile output(file);
                    if (output.open(QIODevice::WriteOnly) && output.write(body) == body.size() && output.commit()) {
                        auto files = QDir(dirPath).entryInfoList({"*.img"}, QDir::Files, QDir::Time);
                        qint64 total = 0;
                        for (qsizetype index = 0; index < files.size(); ++index) {
                            total += files[index].size();
                            if (total > 64 * 1024 * 1024 || index >= 512)
                                QFile::remove(files[index].absoluteFilePath());
                        }
                        emit musicArtworkReady(key, QUrl::fromLocalFile(file).toString());
                        startNextMusicArt();
                        return;
                    }
                }
            }
            emit musicArtworkReady(key, {});
            startNextMusicArt();
        }));
    }
}

void CoreClient::fetchYouTubeFeed(const QString &kind)
{
    if (!connected()) {
        emit youtubeFeedReady({{"status", "offline"}, {"message", tr("ASTRA Core offline.")}, {"items", QVariantList{}}});
        return;
    }
    const auto origin = address();
    const auto encoded = QString::fromUtf8(QUrl::toPercentEncoding(kind.trimmed().isEmpty() ? QStringLiteral("trending") : kind.trimmed()));
    send("/v1/youtube/feed?kind=" + encoded, {}, {}, 25000, 1024 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit youtubeFeedReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}, {"items", QVariantList{}}});
    });
}

void CoreClient::searchYouTube(const QString &query)
{
    if (!connected()) {
        emit youtubeSearchReady({{"status", "offline"}, {"message", tr("ASTRA Core offline.")}, {"items", QVariantList{}}});
        return;
    }
    const auto trimmed = query.trimmed();
    if (trimmed.isEmpty()) {
        emit youtubeSearchReady({{"status", "connected"}, {"items", QVariantList{}}});
        return;
    }
    const auto origin = address();
    const auto encoded = QString::fromUtf8(QUrl::toPercentEncoding(trimmed));
    send("/v1/youtube/search?q=" + encoded, {}, {}, 25000, 1024 * 1024,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != address()) return;
        emit youtubeSearchReady(error.isEmpty()
            ? QJsonDocument::fromJson(body).object().toVariantMap()
            : QVariantMap{{"status", "unavailable"}, {"message", error}, {"items", QVariantList{}}});
    });
}

void CoreClient::playYouTube(const QString &videoId, const QString &title, const QString &channel)
{
    if (!connected() || videoId.trimmed().isEmpty()) {
        emit youtubePlayReady({{"ok", false}, {"message", tr("ASTRA Core offline.")}});
        return;
    }
    const auto origin = m_base;
    const auto payload = QJsonDocument(QJsonObject{
        {"video_id", videoId.trimmed()},
        {"title", title},
        {"channel", channel}
    }).toJson(QJsonDocument::Compact);
    send("/v1/youtube/play", payload, "application/json", 25000, 32768,
         [this, origin](const QByteArray &body, const QString &error) {
        if (origin != m_base) return;
        auto map = QJsonDocument::fromJson(body).object().toVariantMap();
        if (!error.isEmpty()) {
            map.insert("ok", false);
            if (map.value("message").toString().isEmpty()) map.insert("message", error);
        } else if (map.value("ok").toBool() && !map.value("path").toString().isEmpty()) {
            QUrl streamUrl = origin;
            streamUrl.setPath(map.value("path").toString());
            map.insert("stream_url", streamUrl.toString());
        }
        emit youtubePlayReady(map);
    });
}

QString CoreClient::youtubeArtwork(const QString &key)
{
    static const QRegularExpression valid("^[a-f0-9]{64}$");
    if (!valid.match(key).hasMatch() || m_base.isEmpty())
        return {};
    const QString dirPath = QStandardPaths::writableLocation(QStandardPaths::CacheLocation)
        + "/music-art/" + originKey(m_base.toString(QUrl::FullyEncoded));
    const QString file = dirPath + "/yt_" + key + ".img";
    if (QFile::exists(file)) {
        QImageReader cached(file);
        if (cached.canRead())
            return QUrl::fromLocalFile(file).toString();
        QFile::remove(file);
    }
    if (m_musicArtRequests.contains("yt_" + key) || m_credentialsBlocked)
        return {};
    m_musicArtRequests.insert("yt_" + key, send("/v1/youtube/art/" + key, {}, {}, 15000, 6 * 1024 * 1024,
        [this, key, dirPath, file](const QByteArray &body, const QString &error) {
        m_musicArtRequests.remove("yt_" + key);
        if (error.isEmpty()) {
            QBuffer buffer;
            buffer.setData(body);
            buffer.open(QIODevice::ReadOnly);
            QImageReader reader(&buffer);
            const QSize size = reader.size();
            if (size.isValid() && size.width() <= 4096 && size.height() <= 4096 && QDir().mkpath(dirPath)) {
                QSaveFile output(file);
                if (output.open(QIODevice::WriteOnly) && output.write(body) == body.size() && output.commit()) {
                    emit youtubeArtworkReady(key, QUrl::fromLocalFile(file).toString());
                    return;
                }
            }
        }
        emit youtubeArtworkReady(key, {});
    }));
    return {};
}
