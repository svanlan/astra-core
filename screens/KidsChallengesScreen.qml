import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra

Rectangle {
    id: screen
    required property var core
    property var voice: null
    signal backRequested()

    // Live state synced from ASTRA-CORE (child-profile-scoped!)
    readonly property var chState: (core && core.juniorChallenges) ? core.juniorChallenges : ({})
    readonly property string childName: String(chState.child_name || (core && core.juniorState && core.juniorState.profile ? core.juniorState.profile.child_name : "Jensen") || "Jensen")
    readonly property int starBalance: Number(chState.star_balance || 0)
    readonly property var featuredDaily: chState.featured_daily || null
    readonly property var dadChallenges: chState.dad_challenges || []
    readonly property var allChallenges: chState.challenges || []
    readonly property var categories: chState.categories || []
    readonly property var activeSession: chState.active_session || null
    readonly property var pendingApprovals: chState.pending_approvals || []
    readonly property var completedSessions: chState.completed_sessions || []
    readonly property var completedTodayIds: chState.completed_today_ids || []
    readonly property var achievements: chState.achievements || []
    readonly property var rewards: chState.rewards || []
    readonly property var equipped: chState.equipped || ({})
    readonly property bool allowAstraSuggest: chState.config ? Boolean(chState.config.allow_astra_generated) : true
    readonly property bool reducedMotion: chState.config ? Boolean(chState.config.reduced_motion) : false

    // Active cosmetic backdrop & accessory
    readonly property var eqBackdrop: (equipped && equipped.backdrop && equipped.backdrop.preview) ? equipped.backdrop.preview : null
    readonly property var eqAccessory: (equipped && equipped.accessory && equipped.accessory.preview) ? equipped.accessory.preview : null

    // UI navigation state
    property string activeTab: "board" // board | mission | achievements | rewards
    property string typeFilter: "all"  // all | quick | epic | dad | completed
    property string categoryFilter: "All"
    property string rewardTab: "cosmetic" // cosmetic | real_world
    property var selectedChallenge: null
    property string toastText: ""
    property bool toastError: false

    // Interactive mission timer & steps
    property int timerRemaining: 0
    property bool timerRunning: false
    property var checkedSteps: ({})
    property string lastHintText: ""

    // Celebration modal state
    property bool celebrationOpen: false
    property string celebrationTitle: ""
    property string celebrationSubtitle: ""
    property int celebrationStars: 0
    property var celebrationBadges: []
    property bool celebrationPendingApproval: false

    radius: 24
    gradient: Gradient {
        GradientStop { position: 0.0; color: eqBackdrop && eqBackdrop.c1 ? eqBackdrop.c1 : "#10193B" }
        GradientStop { position: 1.0; color: eqBackdrop && eqBackdrop.c2 ? eqBackdrop.c2 : "#080E24" }
    }
    border.width: 2
    border.color: eqBackdrop && eqBackdrop.accent ? eqBackdrop.accent : Qt.rgba(0.98, 0.80, 0.22, 0.62)

    onVisibleChanged: {
        if (visible && core && core.refreshJuniorChallenges) {
            core.refreshJuniorChallenges(true)
        }
    }

    onChStateChanged: {
        // Speak optional Dad Challenge announcement once when opening Challenges
        if (visible && chState && chState.dad_announcement && chState.dad_announcement.title) {
            const da = chState.dad_announcement
            speakOut("Hey " + childName + "! Dad left you a special challenge: " + da.title + "! " + da.activity)
            showToast("💌 Special challenge from Dad: " + da.title, false)
        }
        // Keep selectedChallenge synced with activeSession if in mission view
        if (activeTab === "mission" && activeSession && activeSession.challenge && !selectedChallenge) {
            openMission(activeSession.challenge)
        }
    }

    Connections {
        target: screen.core
        function onJuniorChallengeResult(res) {
            if (!res) return
            if (res.ok === false) {
                screen.showToast(res.error || "Could not update challenge.", true)
                return
            }
            const act = String(res.action || "")
            if (act === "start") {
                const s = res.session || null
                if (s && s.challenge) {
                    screen.openMission(s.challenge)
                    screen.speakOut("Let's go! " + s.challenge.title + "! " + s.challenge.instructions)
                }
            } else if (act === "complete") {
                const r = res.result || res
                screen.timerRunning = false
                const ch = (r.session && r.session.challenge) ? r.session.challenge : screen.selectedChallenge
                screen.celebrationTitle = r.pending_approval
                    ? "Sent to Dad!"
                    : (r.stars_awarded > 0 ? "CHALLENGE COMPLETE!" : "AWESOME JOB!")
                screen.celebrationSubtitle = r.pending_approval
                    ? ("Awesome work on " + (ch ? ch.title : "your challenge") + "! Dad will approve your stars soon!")
                    : (r.stars_awarded > 0
                        ? ("You rocked " + (ch ? ch.title : "your challenge") + "!")
                        : ("You did " + (ch ? ch.title : "it") + " again! You already earned today's stars."))
                screen.celebrationStars = Number(r.stars_awarded || 0)
                screen.celebrationBadges = r.new_achievements || []
                screen.celebrationPendingApproval = Boolean(r.pending_approval)
                screen.celebrationOpen = true
                if (r.pending_approval) {
                    screen.speakOut("Way to go " + screen.childName + "! I sent this challenge to Dad for approval!")
                } else if (r.stars_awarded > 0) {
                    screen.speakOut("Woohoo! Awesome job " + screen.childName + "! You earned " + r.stars_awarded + " shiny stars!")
                } else {
                    screen.speakOut("Great job doing that challenge again, " + screen.childName + "!")
                }
            } else if (act === "redeem") {
                const r = res.result || ({})
                const msg = r.reward_type === "real_world"
                    ? ("🎁 Requested " + r.reward_title + "! Dad will fulfill it soon!")
                    : ("✨ Unlocked & equipped " + r.reward_title + "!")
                screen.showToast(msg, false)
                screen.speakOut("Awesome! You unlocked " + (r.reward_title || "a new reward") + "!")
            } else if (act === "equip") {
                screen.showToast("✨ Style updated!", false)
            } else if (act === "suggest" && res.challenge) {
                screen.openMission(res.challenge)
                screen.speakOut("I invented a fun idea for you: " + res.challenge.title + "! " + res.challenge.activity)
            } else if (act === "abandon") {
                screen.timerRunning = false
                screen.activeTab = "board"
                screen.selectedChallenge = null
                screen.showToast("No problem — pick any adventure you like!", false)
            }
        }
    }

    Timer {
        id: missionTimer
        interval: 1000
        repeat: true
        running: screen.visible && screen.timerRunning && screen.timerRemaining > 0
        onTriggered: {
            screen.timerRemaining = Math.max(0, screen.timerRemaining - 1)
            if (screen.timerRemaining === 0) {
                screen.timerRunning = false
                screen.speakOut("Time's up! Amazing job, " + screen.childName + "!")
                screen.showToast("⏰ Timer finished! Tap Complete Challenge if you're done!", false)
            }
        }
    }

    Timer {
        id: toastTimer
        interval: 3400
        onTriggered: screen.toastText = ""
    }

    function showToast(msg, isErr) {
        toastText = msg
        toastError = Boolean(isErr)
        toastTimer.restart()
    }

    function speakOut(text) {
        if (core && core.speakKids && text) core.speakKids(text)
    }

    function fmtClock(sec) {
        const s = Math.max(0, Math.floor(sec))
        const m = Math.floor(s / 60)
        const r = s % 60
        return String(m) + ":" + (r < 10 ? "0" : "") + String(r)
    }

    function openFromVoice(tab, challengeId) {
        if (tab === "achievements" || tab === "rewards") {
            activeTab = tab
            return
        }
        if (challengeId) {
            for (let c of allChallenges) {
                if (c.id === challengeId) {
                    openMission(c)
                    return
                }
            }
        }
        activeTab = "board"
    }

    function openMission(ch) {
        if (!ch) return
        selectedChallenge = ch
        activeTab = "mission"
        checkedSteps = ({})
        lastHintText = ""
        timerRunning = false
        timerRemaining = Number(ch.timer_seconds || 0)
    }

    function openMysteryMission() {
        if (!allChallenges.length) return
        const pick = allChallenges[Math.floor(Math.random() * allChallenges.length)]
        openMission(pick)
        speakOut("Mystery Mission! " + pick.title + "! " + pick.activity)
    }

    function isSessionForSelected() {
        return Boolean(activeSession && selectedChallenge && activeSession.challenge_id === selectedChallenge.id)
    }

    function filteredChallenges() {
        if (typeFilter === "completed") {
            const out = []
            for (let s of completedSessions) {
                if (s && s.challenge) out.push(s.challenge)
            }
            return out
        }
        const out = []
        for (let c of allChallenges) {
            if (typeFilter === "quick" && c.challenge_type !== "quick") continue
            if (typeFilter === "epic" && c.challenge_type !== "epic") continue
            if (typeFilter === "dad" && c.challenge_type !== "dad") continue
            if (categoryFilter !== "All" && c.category !== categoryFilter) continue
            out.push(c)
        }
        return out
    }

    function filteredRewards() {
        const out = []
        for (let r of rewards) {
            if (r.reward_type === rewardTab) out.push(r)
        }
        return out
    }

    // ---- Reusable Illustrated Vector Badge / Custom Artwork Component ----
    component ChallengeBadge: Item {
        id: badgeRoot
        property string iconKey: "star"
        property string artworkUrl: ""
        property string accentColor: "#FACC15"
        property bool grayscaleLocked: false

        readonly property string resolvedArt: (artworkUrl && core && core.juniorFullUrl) ? core.juniorFullUrl(artworkUrl) : artworkUrl

        Image {
            anchors.fill: parent
            visible: badgeRoot.resolvedArt.length > 0 && status === Image.Ready
            source: badgeRoot.resolvedArt
            fillMode: Image.PreserveAspectCrop
            opacity: badgeRoot.grayscaleLocked ? 0.35 : 1.0
        }

        Canvas {
            anchors.fill: parent
            visible: !(badgeRoot.resolvedArt.length > 0)
            opacity: badgeRoot.grayscaleLocked ? 0.38 : 1.0
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            Component.onCompleted: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                const w = width, h = height
                if (w <= 4 || h <= 4) return
                ctx.clearRect(0, 0, w, h)
                const cx = w / 2, cy = h / 2, r = Math.min(w, h) * 0.40
                const k = badgeRoot.iconKey

                // Glowing medallion backdrop
                const bg = ctx.createRadialGradient(cx, cy, r * 0.1, cx, cy, r * 1.18)
                bg.addColorStop(0, "rgba(255,255,255,0.28)")
                bg.addColorStop(1, "rgba(255,255,255,0.04)")
                ctx.fillStyle = bg
                ctx.beginPath(); ctx.arc(cx, cy, r * 1.12, 0, Math.PI * 2); ctx.fill()

                ctx.save(); ctx.translate(cx, cy)
                if (k === "racer" || k === "lambo") {
                    ctx.fillStyle = k === "lambo" ? "#84CC16" : "#EF4444"
                    ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.2
                    ctx.beginPath()
                    ctx.moveTo(-r * 0.92, r * 0.22); ctx.lineTo(-r * 0.85, -r * 0.10); ctx.lineTo(-r * 0.32, -r * 0.44)
                    ctx.lineTo(r * 0.32, -r * 0.44); ctx.lineTo(r * 0.90, -r * 0.04); ctx.lineTo(r * 0.94, r * 0.24)
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#38BDF8"
                    ctx.beginPath(); ctx.moveTo(-r * 0.26, -r * 0.36); ctx.lineTo(r * 0.24, -r * 0.36); ctx.lineTo(r * 0.48, -r * 0.10); ctx.lineTo(-r * 0.40, -r * 0.10); ctx.closePath(); ctx.fill()
                    ctx.fillStyle = "#0F172A"
                    ctx.beginPath(); ctx.arc(-r * 0.50, r * 0.28, r * 0.25, 0, Math.PI * 2); ctx.fill()
                    ctx.beginPath(); ctx.arc(r * 0.50, r * 0.28, r * 0.25, 0, Math.PI * 2); ctx.fill()
                    ctx.fillStyle = "#FEF08A"
                    ctx.beginPath(); ctx.arc(-r * 0.50, r * 0.28, r * 0.10, 0, Math.PI * 2); ctx.fill()
                    ctx.beginPath(); ctx.arc(r * 0.50, r * 0.28, r * 0.10, 0, Math.PI * 2); ctx.fill()
                } else if (k === "monster_truck") {
                    ctx.fillStyle = "#F97316"; ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 2.2
                    ctx.beginPath()
                    ctx.moveTo(-r * 0.76, r * 0.02); ctx.lineTo(-r * 0.76, -r * 0.30); ctx.lineTo(-r * 0.34, -r * 0.62)
                    ctx.lineTo(r * 0.32, -r * 0.62); ctx.lineTo(r * 0.52, -r * 0.24); ctx.lineTo(r * 0.80, -r * 0.18); ctx.lineTo(r * 0.80, r * 0.02)
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#0F172A"; ctx.strokeStyle = "#94A3B8"; ctx.lineWidth = 2.5
                    ctx.beginPath(); ctx.arc(-r * 0.48, r * 0.32, r * 0.36, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                    ctx.beginPath(); ctx.arc(r * 0.48, r * 0.32, r * 0.36, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#FACC15"
                    ctx.beginPath(); ctx.arc(-r * 0.48, r * 0.32, r * 0.14, 0, Math.PI * 2); ctx.fill()
                    ctx.beginPath(); ctx.arc(r * 0.48, r * 0.32, r * 0.14, 0, Math.PI * 2); ctx.fill()
                } else if (k === "lego") {
                    const cols = ["#EF4444", "#FACC15", "#38BDF8"]
                    for (let i = 0; i < 3; i++) {
                        const y = r * (0.34 - i * 0.42), bw = r * (1.28 - i * 0.24)
                        ctx.fillStyle = cols[i]; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2
                        ctx.fillRect(-bw / 2, y, bw, r * 0.38); ctx.strokeRect(-bw / 2, y, bw, r * 0.38)
                        ctx.fillRect(-bw * 0.30, y - r * 0.12, r * 0.22, r * 0.12)
                        ctx.fillRect(bw * 0.08, y - r * 0.12, r * 0.22, r * 0.12)
                    }
                } else if (k === "space" || k === "planet") {
                    ctx.fillStyle = "#F97316"; ctx.beginPath(); ctx.moveTo(-r * 0.24, r * 0.56); ctx.lineTo(0, r * 0.98); ctx.lineTo(r * 0.24, r * 0.56); ctx.closePath(); ctx.fill()
                    ctx.fillStyle = "#EF4444"
                    ctx.beginPath(); ctx.moveTo(-r * 0.32, r * 0.18); ctx.lineTo(-r * 0.70, r * 0.68); ctx.lineTo(-r * 0.32, r * 0.58); ctx.closePath(); ctx.fill()
                    ctx.beginPath(); ctx.moveTo(r * 0.32, r * 0.18); ctx.lineTo(r * 0.70, r * 0.68); ctx.lineTo(r * 0.32, r * 0.58); ctx.closePath(); ctx.fill()
                    ctx.fillStyle = "#F8FAFC"; ctx.beginPath(); ctx.moveTo(0, -r * 0.90); ctx.quadraticCurveTo(r * 0.46, -r * 0.25, r * 0.34, r * 0.60); ctx.lineTo(-r * 0.34, r * 0.60); ctx.quadraticCurveTo(-r * 0.46, -r * 0.25, 0, -r * 0.90); ctx.closePath(); ctx.fill()
                    ctx.fillStyle = "#38BDF8"; ctx.beginPath(); ctx.arc(0, -r * 0.10, r * 0.22, 0, Math.PI * 2); ctx.fill(); ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2; ctx.stroke()
                } else if (k === "dino") {
                    ctx.fillStyle = "#22C55E"; ctx.strokeStyle = "#DCFCE7"; ctx.lineWidth = 2.2
                    ctx.beginPath(); ctx.ellipse(-r * 0.65, -r * 0.14, r * 1.08, r * 0.70); ctx.fill(); ctx.stroke()
                    ctx.beginPath(); ctx.arc(r * 0.46, -r * 0.38, r * 0.34, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#FFFFFF"; ctx.beginPath(); ctx.arc(r * 0.56, -r * 0.46, r * 0.10, 0, Math.PI * 2); ctx.fill()
                    ctx.fillStyle = "#0F172A"; ctx.beginPath(); ctx.arc(r * 0.58, -r * 0.46, r * 0.05, 0, Math.PI * 2); ctx.fill()
                } else if (k === "detective" || k === "treasure") {
                    ctx.strokeStyle = "#FEF08A"; ctx.lineWidth = 5; ctx.lineCap = "round"
                    ctx.beginPath(); ctx.moveTo(r * 0.28, r * 0.28); ctx.lineTo(r * 0.78, r * 0.78); ctx.stroke()
                    ctx.fillStyle = "rgba(56,189,248,0.45)"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 3.5
                    ctx.beginPath(); ctx.arc(-r * 0.12, -r * 0.12, r * 0.50, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                } else if (k === "kindness") {
                    ctx.fillStyle = "#F472B6"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5
                    ctx.beginPath()
                    ctx.moveTo(0, r * 0.70)
                    ctx.bezierCurveTo(-r * 0.95, r * 0.15, -r * 0.88, -r * 0.75, 0, -r * 0.22)
                    ctx.bezierCurveTo(r * 0.88, -r * 0.75, r * 0.95, r * 0.15, 0, r * 0.70)
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                } else if (k === "athlete" || k === "balance" || k === "dance") {
                    ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.5
                    ctx.beginPath()
                    ctx.moveTo(r * 0.18, -r * 0.88); ctx.lineTo(-r * 0.52, r * 0.06); ctx.lineTo(0, r * 0.06)
                    ctx.lineTo(-r * 0.22, r * 0.88); ctx.lineTo(r * 0.54, -r * 0.12); ctx.lineTo(r * 0.04, -r * 0.12)
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                } else if (k === "crown") {
                    ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FEF9C3"; ctx.lineWidth = 2.5
                    ctx.beginPath()
                    ctx.moveTo(-r * 0.80, r * 0.52); ctx.lineTo(-r * 0.88, -r * 0.42); ctx.lineTo(-r * 0.36, r * 0.06)
                    ctx.lineTo(0, -r * 0.64); ctx.lineTo(r * 0.36, r * 0.06); ctx.lineTo(r * 0.88, -r * 0.42); ctx.lineTo(r * 0.80, r * 0.52)
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                    ctx.fillStyle = "#EF4444"; ctx.beginPath(); ctx.arc(0, r * 0.20, r * 0.14, 0, Math.PI * 2); ctx.fill()
                } else if (k === "orb") {
                    ctx.fillStyle = "#1E293B"; ctx.strokeStyle = badgeRoot.accentColor; ctx.lineWidth = 5
                    ctx.beginPath(); ctx.arc(0, 0, r * 0.72, 0, Math.PI * 2); ctx.fill(); ctx.stroke()
                    ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 3; ctx.lineCap = "round"
                    ctx.beginPath(); ctx.arc(-r * 0.24, r * 0.06, r * 0.14, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke()
                    ctx.beginPath(); ctx.arc(r * 0.24, r * 0.06, r * 0.14, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke()
                } else if (k === "book" || k === "story") {
                    ctx.fillStyle = "#4ADE80"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.4
                    ctx.fillRect(-r * 0.74, -r * 0.54, r * 0.70, r * 1.08); ctx.strokeRect(-r * 0.74, -r * 0.54, r * 0.70, r * 1.08)
                    ctx.fillStyle = "#86EFAC"
                    ctx.fillRect(r * 0.04, -r * 0.54, r * 0.70, r * 1.08); ctx.strokeRect(r * 0.04, -r * 0.54, r * 0.70, r * 1.08)
                } else {
                    // Golden star / trophy emblem
                    ctx.fillStyle = "#FACC15"; ctx.strokeStyle = "#FFFFFF"; ctx.lineWidth = 2.4
                    ctx.beginPath()
                    for (let i = 0; i < 10; i++) {
                        const a = i * Math.PI / 5 - Math.PI / 2
                        const rr = i % 2 === 0 ? r * 0.86 : r * 0.40
                        if (i === 0) ctx.moveTo(Math.cos(a) * rr, Math.sin(a) * rr)
                        else ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr)
                    }
                    ctx.closePath(); ctx.fill(); ctx.stroke()
                }
                ctx.restore()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        // ==================== TOP ADVENTURE HEADER ====================
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Text {
                text: (screen.eqAccessory && screen.eqAccessory.badge ? (screen.eqAccessory.badge + " ") : "🏆 ") + screen.childName + "'s Challenges"
                color: "#FEF08A"
                font.family: Theme.display
                font.pixelSize: 25
                font.bold: true
            }

            // Star Balance Pill (tappable -> Rewards!)
            Rectangle {
                implicitHeight: 40; implicitWidth: starRow.implicitWidth + 26; radius: 20
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#F59E0B" }
                    GradientStop { position: 1.0; color: "#B45309" }
                }
                border.width: 2; border.color: "#FEF08A"
                RowLayout {
                    id: starRow; anchors.centerIn: parent; spacing: 6
                    Text { text: "⭐"; font.pixelSize: 18 }
                    Text { text: screen.starBalance + " Stars"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 16; font.bold: true }
                }
                KidsTapFeedback { onTapped: screen.activeTab = "rewards" }
            }

            Item { Layout.fillWidth: true }

            // 4 Friendly Adventure Tabs
            Repeater {
                model: [
                    { k: "board",        l: "🗺️ Board" },
                    { k: "mission",      l: screen.activeSession ? "⚡ Active ●" : "⚡ Mission" },
                    { k: "achievements", l: "🏅 Badges" },
                    { k: "rewards",      l: "🎁 Rewards" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool sel: screen.activeTab === modelData.k
                    implicitHeight: 38; implicitWidth: tabLbl.implicitWidth + 24; radius: 19
                    color: sel ? "#7C3AED" : Qt.rgba(1, 1, 1, 0.10)
                    border.width: sel ? 2 : 1; border.color: sel ? "#FDE047" : Qt.rgba(1, 1, 1, 0.22)
                    Text { id: tabLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                    KidsTapFeedback {
                        onTapped: {
                            if (modelData.k === "mission" && !screen.selectedChallenge) {
                                if (screen.activeSession && screen.activeSession.challenge) screen.openMission(screen.activeSession.challenge)
                                else if (screen.featuredDaily) screen.openMission(screen.featuredDaily)
                            }
                            screen.activeTab = modelData.k
                        }
                    }
                }
            }
        }

        // Optional Feedback Toast Banner
        Rectangle {
            visible: screen.toastText.length > 0
            Layout.fillWidth: true; implicitHeight: 34; radius: 12
            color: screen.toastError ? Qt.rgba(0.94, 0.27, 0.27, 0.35) : Qt.rgba(0.13, 0.77, 0.37, 0.28)
            border.width: 1; border.color: screen.toastError ? "#FCA5A5" : "#86EFAC"
            Text { anchors.centerIn: parent; text: screen.toastText; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
        }

        // ==================== TAB 1: ADVENTURE BOARD ====================
        Flickable {
            visible: screen.activeTab === "board"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width
            contentHeight: boardCol.implicitHeight + 16
            clip: true

            ColumnLayout {
                id: boardCol
                width: parent.width
                spacing: 12

                // A. PROMINENT DAD CHALLENGE BANNER (shown whenever Dad assigned a custom challenge!)
                Rectangle {
                    id: dadBanner
                    visible: screen.dadChallenges.length > 0
                    Layout.fillWidth: true; implicitHeight: 96; radius: 22
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "#BE185D" }
                        GradientStop { position: 1.0; color: "#7C3AED" }
                    }
                    border.width: 2.5; border.color: "#FDE047"
                    readonly property var topDad: screen.dadChallenges.length > 0 ? screen.dadChallenges[0] : null
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 14
                        ChallengeBadge {
                            Layout.preferredWidth: 70; Layout.preferredHeight: 70
                            iconKey: dadBanner.topDad ? (dadBanner.topDad.icon || "crown") : "crown"
                            artworkUrl: dadBanner.topDad ? (dadBanner.topDad.artwork_url || "") : ""
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 3
                            RowLayout {
                                spacing: 8
                                Rectangle {
                                    implicitHeight: 22; implicitWidth: dadTag.implicitWidth + 14; radius: 11; color: "#FDE047"
                                    Text { id: dadTag; anchors.centerIn: parent; text: "💌 SPECIAL FROM DAD!"; color: "#1E1B4B"; font.pixelSize: 11; font.bold: true }
                                }
                                Text {
                                    text: dadBanner.topDad ? ("⭐ +" + dadBanner.topDad.stars + " Stars") : ""
                                    color: "#FEF08A"; font.bold: true; font.pixelSize: 13
                                }
                            }
                            Text {
                                text: dadBanner.topDad ? (dadBanner.topDad.title || "") : ""
                                color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 21; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true
                            }
                            Text {
                                text: dadBanner.topDad ? (dadBanner.topDad.activity || "") : ""
                                color: "#FCE7F3"; font.pixelSize: 13; elide: Text.ElideRight; Layout.fillWidth: true
                            }
                        }
                        Rectangle {
                            implicitWidth: 152; implicitHeight: 48; radius: 24; color: "#22C55E"; border.width: 2; border.color: "#DCFCE7"
                            Text { anchors.centerIn: parent; text: "🚀 Let's Do It!"; color: "#052E16"; font.bold: true; font.pixelSize: 15 }
                            KidsTapFeedback { onTapped: if (dadBanner.topDad) screen.openMission(dadBanner.topDad) }
                        }
                    }
                }

                // B. FEATURED DAILY CHALLENGE HERO CARD
                Rectangle {
                    visible: screen.featuredDaily !== null
                    Layout.fillWidth: true; implicitHeight: 142; radius: 24
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: screen.featuredDaily ? screen.featuredDaily.color1 : "#F97316" }
                        GradientStop { position: 1.0; color: screen.featuredDaily ? screen.featuredDaily.color2 : "#7C2D12" }
                    }
                    border.width: 2.5; border.color: "#FEF08A"

                    RowLayout {
                        anchors.fill: parent; anchors.margins: 16; spacing: 16
                        ChallengeBadge {
                            Layout.preferredWidth: 106; Layout.preferredHeight: 106
                            iconKey: screen.featuredDaily ? (screen.featuredDaily.icon || "star") : "star"
                            artworkUrl: screen.featuredDaily ? (screen.featuredDaily.artwork_url || "") : ""
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 5
                            RowLayout {
                                spacing: 8
                                Rectangle {
                                    implicitHeight: 24; implicitWidth: 156; radius: 12; color: Qt.rgba(0, 0, 0, 0.34)
                                    Text { anchors.centerIn: parent; text: "☀ TODAY'S DAILY QUEST"; color: "#FEF08A"; font.pixelSize: 11; font.bold: true }
                                }
                                Rectangle {
                                    implicitHeight: 24; implicitWidth: dailyStarLbl.implicitWidth + 16; radius: 12; color: "#FACC15"
                                    Text { id: dailyStarLbl; anchors.centerIn: parent; text: "⭐ +" + (screen.featuredDaily ? screen.featuredDaily.stars : 15); color: "#1E1B4B"; font.pixelSize: 12; font.bold: true }
                                }
                                Rectangle {
                                    visible: Boolean(screen.featuredDaily && screen.featuredDaily.supervision_required)
                                    implicitHeight: 24; implicitWidth: 96; radius: 12; color: "#0284C7"
                                    Text { anchors.centerIn: parent; text: "👨‍👦 With Dad"; color: "#FFFFFF"; font.pixelSize: 11; font.bold: true }
                                }
                            }
                            Text {
                                text: screen.featuredDaily ? screen.featuredDaily.title : ""
                                color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 27; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true
                            }
                            Text {
                                text: screen.featuredDaily ? screen.featuredDaily.activity : ""
                                color: "#FEF9C3"; font.pixelSize: 15; wrapMode: Text.WordWrap; maximumLineCount: 2; Layout.fillWidth: true
                            }
                        }
                        ColumnLayout {
                            spacing: 8
                            Rectangle {
                                implicitWidth: 174; implicitHeight: 50; radius: 25
                                color: "#22C55E"; border.width: 2; border.color: "#DCFCE7"
                                Text { anchors.centerIn: parent; text: "🚀 Start Challenge"; color: "#052E16"; font.family: Theme.display; font.pixelSize: 16; font.bold: true }
                                KidsTapFeedback {
                                    onTapped: {
                                        if (!screen.featuredDaily) return
                                        screen.openMission(screen.featuredDaily)
                                        if (screen.core && screen.core.juniorChallengeAction) {
                                            screen.core.juniorChallengeAction("start", { challenge_id: screen.featuredDaily.id })
                                        }
                                    }
                                }
                            }
                            Rectangle {
                                implicitWidth: 174; implicitHeight: 38; radius: 19
                                color: Qt.rgba(0, 0, 0, 0.30); border.width: 1.5; border.color: "#FFFFFF"
                                Text { anchors.centerIn: parent; text: "🔊 Read to Me"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                                KidsTapFeedback {
                                    onTapped: if (screen.featuredDaily) screen.speakOut("Today's daily challenge is " + screen.featuredDaily.title + "! " + screen.featuredDaily.instructions)
                                }
                            }
                        }
                    }
                }

                // C. TYPE FILTER + MYSTERY MISSION + ASTRA IDEA BAR
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Repeater {
                        model: [
                            { k: "all",       l: "✨ All" },
                            { k: "quick",     l: "⚡ Quick (1-5m)" },
                            { k: "epic",      l: "🏔️ Epic" },
                            { k: "dad",       l: "💌 From Dad" },
                            { k: "completed", l: "✅ Completed (" + screen.completedSessions.length + ")" }
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool sel: screen.typeFilter === modelData.k
                            implicitHeight: 36; implicitWidth: tfLbl.implicitWidth + 22; radius: 18
                            color: sel ? "#3B82F6" : Qt.rgba(1, 1, 1, 0.10)
                            border.width: sel ? 2 : 1; border.color: sel ? "#93C5FD" : Qt.rgba(1, 1, 1, 0.22)
                            Text { id: tfLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                            KidsTapFeedback { onTapped: screen.typeFilter = modelData.k }
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Rectangle {
                        implicitHeight: 38; implicitWidth: 156; radius: 19
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#A855F7" }
                            GradientStop { position: 1.0; color: "#EC4899" }
                        }
                        border.width: 1.8; border.color: "#FDE047"
                        Text { anchors.centerIn: parent; text: "🎲 Mystery Mission"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                        KidsTapFeedback { onTapped: screen.openMysteryMission() }
                    }
                    Rectangle {
                        visible: screen.allowAstraSuggest
                        implicitHeight: 38; implicitWidth: 138; radius: 19
                        color: "#0284C7"; border.width: 1.5; border.color: "#7DD3FC"
                        Text { anchors.centerIn: parent; text: "✨ ASTRA Idea"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 13 }
                        KidsTapFeedback {
                            onTapped: if (screen.core && screen.core.juniorChallengeAction) screen.core.juniorChallengeAction("suggest", { category: screen.categoryFilter === "All" ? "" : screen.categoryFilter })
                        }
                    }
                }

                // D. CATEGORY PILLS STRIP
                Flickable {
                    Layout.fillWidth: true; implicitHeight: 36
                    contentWidth: catRow.implicitWidth + 8; contentHeight: 36; clip: true
                    Row {
                        id: catRow; spacing: 7
                        Repeater {
                            model: ["All"].concat(screen.categories)
                            delegate: Rectangle {
                                required property string modelData
                                readonly property bool sel: screen.categoryFilter === modelData
                                height: 32; width: cLbl.implicitWidth + 20; radius: 16
                                color: sel ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.09)
                                border.width: 1; border.color: sel ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.18)
                                Text { id: cLbl; anchors.centerIn: parent; text: modelData; color: sel ? "#0F172A" : "#E2E8F0"; font.bold: true; font.pixelSize: 12 }
                                KidsTapFeedback { onTapped: screen.categoryFilter = modelData }
                            }
                        }
                    }
                }

                // E. COLORFUL ILLUSTRATED CHALLENGE CARDS GRID
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: 12
                    rowSpacing: 12
                    Repeater {
                        model: screen.filteredChallenges()
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool doneToday: screen.completedTodayIds.indexOf(modelData.id) >= 0
                            readonly property bool isActive: Boolean(screen.activeSession && screen.activeSession.challenge_id === modelData.id)
                            Layout.fillWidth: true
                            implicitHeight: 112
                            radius: 22
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: modelData.color1 || "#3B82F6" }
                                GradientStop { position: 1.0; color: modelData.color2 || "#1E3A8A" }
                            }
                            border.width: isActive ? 3 : 2
                            border.color: isActive ? "#4ADE80" : (doneToday ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.34))

                            RowLayout {
                                anchors.fill: parent; anchors.margins: 12; spacing: 12
                                ChallengeBadge {
                                    Layout.preferredWidth: 74; Layout.preferredHeight: 74
                                    iconKey: modelData.icon || "star"
                                    artworkUrl: modelData.artwork_url || ""
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 3
                                    RowLayout {
                                        spacing: 6
                                        Text {
                                            text: modelData.title || ""
                                            color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true
                                            elide: Text.ElideRight; Layout.fillWidth: true
                                        }
                                        Rectangle {
                                            implicitHeight: 24; implicitWidth: cardStar.implicitWidth + 14; radius: 12; color: "#FACC15"
                                            Text { id: cardStar; anchors.centerIn: parent; text: "⭐ " + (modelData.stars || 10); color: "#1E1B4B"; font.pixelSize: 12; font.bold: true }
                                        }
                                    }
                                    Text {
                                        text: modelData.activity || ""
                                        color: "#F8FAFC"; font.pixelSize: 13; wrapMode: Text.WordWrap; maximumLineCount: 2; Layout.fillWidth: true
                                    }
                                    RowLayout {
                                        spacing: 6
                                        Text { text: (modelData.duration_min || 5) + " min · " + (modelData.category || ""); color: "#E0F2FE"; font.pixelSize: 11; font.bold: true }
                                        Text { visible: Boolean(modelData.supervision_required); text: "👨‍👦 With Dad"; color: "#FEF08A"; font.pixelSize: 11; font.bold: true }
                                        Text { visible: isActive; text: "⚡ ACTIVE"; color: "#86EFAC"; font.pixelSize: 11; font.bold: true }
                                        Text { visible: doneToday && !isActive; text: "✅ Done Today"; color: "#FEF08A"; font.pixelSize: 11; font.bold: true }
                                    }
                                }
                            }
                            KidsTapFeedback { onTapped: screen.openMission(modelData) }
                        }
                    }
                }
            }
        }

        // ==================== TAB 2: INTERACTIVE MISSION EXPERIENCE ====================
        Rectangle {
            id: missionPanel
            visible: screen.activeTab === "mission"
            Layout.fillWidth: true; Layout.fillHeight: true
            radius: 22
            color: Qt.rgba(0.06, 0.10, 0.24, 0.85)
            border.width: 2
            border.color: missionPanel.ch ? (missionPanel.ch.color1 || "#38BDF8") : "#38BDF8"

            readonly property var ch: screen.selectedChallenge || (screen.activeSession ? screen.activeSession.challenge : screen.featuredDaily)
            readonly property bool started: Boolean(ch && screen.activeSession && screen.activeSession.challenge_id === ch.id)
            readonly property bool paused: Boolean(started && screen.activeSession.status === "paused")

            ColumnLayout {
                anchors.fill: parent; anchors.margins: 16; spacing: 12

                // Top Mission Hero
                RowLayout {
                    Layout.fillWidth: true; spacing: 16
                    Rectangle {
                        implicitWidth: 112; implicitHeight: 112; radius: 22
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: missionPanel.ch ? (missionPanel.ch.color1 || "#3B82F6") : "#3B82F6" }
                            GradientStop { position: 1.0; color: missionPanel.ch ? (missionPanel.ch.color2 || "#1E3A8A") : "#1E3A8A" }
                        }
                        border.width: 2; border.color: "#FEF08A"
                        ChallengeBadge {
                            anchors.fill: parent; anchors.margins: 8
                            iconKey: missionPanel.ch ? (missionPanel.ch.icon || "star") : "star"
                            artworkUrl: missionPanel.ch ? (missionPanel.ch.artwork_url || "") : ""
                        }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 6
                        RowLayout {
                            spacing: 8
                            Text {
                                text: missionPanel.ch ? (missionPanel.ch.title || "") : "Pick a Challenge!"
                                color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 28; font.bold: true
                                elide: Text.ElideRight; Layout.fillWidth: true
                            }
                            Rectangle {
                                implicitHeight: 32; implicitWidth: mStar.implicitWidth + 20; radius: 16; color: "#FACC15"
                                Text { id: mStar; anchors.centerIn: parent; text: "⭐ +" + (missionPanel.ch ? (missionPanel.ch.stars || 15) : 15) + " Stars"; color: "#1E1B4B"; font.bold: true; font.pixelSize: 15 }
                            }
                        }
                        Text {
                            text: missionPanel.ch ? (missionPanel.ch.instructions || "") : ""
                            color: "#E0F2FE"; font.pixelSize: 16; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }
                        RowLayout {
                            spacing: 8
                            Rectangle {
                                visible: Boolean(missionPanel.ch && missionPanel.ch.supervision_required)
                                implicitHeight: 28; implicitWidth: 162; radius: 14; color: "#0284C7"; border.width: 1; border.color: "#BAE6FD"
                                Text { anchors.centerIn: parent; text: "👨‍👦 Do This With Dad!"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 12 }
                            }
                            Rectangle {
                                visible: Boolean(missionPanel.ch && missionPanel.ch.approval_required)
                                implicitHeight: 28; implicitWidth: 170; radius: 14; color: "#7C3AED"; border.width: 1; border.color: "#DDD6FE"
                                Text { anchors.centerIn: parent; text: "✋ Dad Approves Stars"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 12 }
                            }
                            Text {
                                visible: Boolean(missionPanel.ch && missionPanel.ch.materials && missionPanel.ch.materials.length > 0)
                                text: "📦 Need: " + (missionPanel.ch && missionPanel.ch.materials ? missionPanel.ch.materials.join(", ") : "")
                                color: "#FDE68A"; font.pixelSize: 13; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true
                            }
                        }
                    }
                }

                // Interactive Step-by-Step Guide + Optional Timer + ASTRA Hints
                RowLayout {
                    Layout.fillWidth: true; Layout.fillHeight: true; spacing: 14

                    // Left: Step-by-step interactive checklist
                    Flickable {
                        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumWidth: 320
                        contentWidth: width; contentHeight: stepCol.implicitHeight + 8; clip: true
                        ColumnLayout {
                            id: stepCol; width: parent.width; spacing: 8
                            Text { text: "MISSION STEPS (TAP EACH STEP AS YOU DO IT!)"; color: "#93C5FD"; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1.2 }
                            Repeater {
                                model: (missionPanel.ch && missionPanel.ch.steps) ? missionPanel.ch.steps : []
                                delegate: Rectangle {
                                    required property int index
                                    required property string modelData
                                    readonly property bool done: Boolean(screen.checkedSteps[index])
                                    Layout.fillWidth: true; implicitHeight: Math.max(48, stTxt.implicitHeight + 18); radius: 16
                                    color: done ? Qt.rgba(0.13, 0.77, 0.37, 0.28) : Qt.rgba(1, 1, 1, 0.08)
                                    border.width: 1.5; border.color: done ? "#4ADE80" : Qt.rgba(1, 1, 1, 0.20)
                                    RowLayout {
                                        anchors.fill: parent; anchors.margins: 10; spacing: 10
                                        Rectangle {
                                            implicitWidth: 28; implicitHeight: 28; radius: 14
                                            color: done ? "#22C55E" : "#3B82F6"
                                            Text { anchors.centerIn: parent; text: done ? "✓" : String(index + 1); color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                                        }
                                        Text { id: stTxt; Layout.fillWidth: true; text: modelData; color: "#FFFFFF"; font.pixelSize: 15; wrapMode: Text.WordWrap }
                                    }
                                    KidsTapFeedback {
                                        onTapped: {
                                            const copy = Object.assign({}, screen.checkedSteps)
                                            copy[index] = !copy[index]
                                            screen.checkedSteps = copy
                                            screen.speakOut(modelData)
                                        }
                                    }
                                }
                            }
                            Rectangle {
                                visible: screen.lastHintText.length > 0
                                Layout.fillWidth: true; implicitHeight: hintLbl.implicitHeight + 18; radius: 14
                                color: Qt.rgba(0.66, 0.33, 0.97, 0.28); border.width: 1.5; border.color: "#D8B4FE"
                                Text { id: hintLbl; anchors.fill: parent; anchors.margins: 9; text: "💡 ASTRA Hint: " + screen.lastHintText; color: "#FEF08A"; font.pixelSize: 14; font.bold: true; wrapMode: Text.WordWrap }
                            }
                        }
                    }

                    // Right: ASTRA Voice Tools & Optional Countdown Timer (fixed width!)
                    ColumnLayout {
                        Layout.fillWidth: false
                        Layout.preferredWidth: 270
                        Layout.minimumWidth: 270
                        Layout.maximumWidth: 270
                        Layout.fillHeight: true; spacing: 10

                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 48; radius: 24
                            color: "#2563EB"; border.width: 1.8; border.color: "#93C5FD"
                            Text { anchors.centerIn: parent; text: "🔊 Read Instructions"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                            KidsTapFeedback {
                                onTapped: {
                                    const ch = missionPanel.ch
                                    if (!ch) return
                                    const mats = (ch.materials && ch.materials.length) ? (" You will need: " + ch.materials.join(", ") + ".") : ""
                                    screen.speakOut(ch.title + ". " + ch.instructions + mats)
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 46; radius: 23
                            color: "#7C3AED"; border.width: 1.8; border.color: "#DDD6FE"
                            Text { anchors.centerIn: parent; text: "💡 Give Me a Hint!"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 15 }
                            KidsTapFeedback {
                                onTapped: {
                                    const ch = missionPanel.ch
                                    if (!ch) return
                                    const hints = (ch.hints && ch.hints.length) ? ch.hints : [ch.instructions]
                                    const idx = screen.activeSession ? (Number(screen.activeSession.hint_index || 0) % hints.length) : 0
                                    screen.lastHintText = hints[idx]
                                    screen.speakOut("Here is a hint! " + hints[idx])
                                    if (screen.activeSession && screen.core && screen.core.juniorChallengeAction) {
                                        screen.core.juniorChallengeAction("hint", { session_id: screen.activeSession.id })
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 46; radius: 23
                            color: Qt.rgba(1, 1, 1, 0.12); border.width: 1.5; border.color: "#67E8F9"
                            Text { anchors.centerIn: parent; text: "🎤 Ask ASTRA a Question"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                            KidsTapFeedback {
                                onTapped: if (screen.voice && screen.voice.pushToTalk) screen.voice.pushToTalk()
                            }
                        }

                        // Optional Activity Timer
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 112; radius: 18
                            color: Qt.rgba(0, 0, 0, 0.30); border.width: 1.5; border.color: "#FDE68A"
                            ColumnLayout {
                                anchors.fill: parent; anchors.margins: 10; spacing: 6
                                Text { Layout.alignment: Qt.AlignHCenter; text: "⏱ OPTIONAL TIMER"; color: "#FDE68A"; font.pixelSize: 11; font.bold: true }
                                Text {
                                    Layout.alignment: Qt.AlignHCenter
                                    text: screen.fmtClock(screen.timerRemaining > 0 ? screen.timerRemaining : 120)
                                    color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 28; font.bold: true
                                }
                                RowLayout {
                                    Layout.alignment: Qt.AlignHCenter; spacing: 8
                                    Rectangle {
                                        implicitWidth: 94; implicitHeight: 30; radius: 15
                                        color: screen.timerRunning ? "#F59E0B" : "#22C55E"
                                        Text { anchors.centerIn: parent; text: screen.timerRunning ? "⏸ Pause" : "▶ Start"; color: "#052E16"; font.bold: true; font.pixelSize: 13 }
                                        KidsTapFeedback {
                                            onTapped: {
                                                if (screen.timerRemaining <= 0) screen.timerRemaining = (missionPanel.ch && missionPanel.ch.timer_seconds > 0) ? missionPanel.ch.timer_seconds : 120
                                                screen.timerRunning = !screen.timerRunning
                                            }
                                        }
                                    }
                                    Rectangle {
                                        implicitWidth: 74; implicitHeight: 30; radius: 15; color: Qt.rgba(1, 1, 1, 0.14)
                                        Text { anchors.centerIn: parent; text: "Reset"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 12 }
                                        KidsTapFeedback {
                                            onTapped: {
                                                screen.timerRunning = false
                                                screen.timerRemaining = (missionPanel.ch && missionPanel.ch.timer_seconds > 0) ? missionPanel.ch.timer_seconds : 120
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                    }
                }

                // Bottom Huge Child-Friendly Mission Controls
                RowLayout {
                    Layout.fillWidth: true; spacing: 10
                    Rectangle {
                        implicitWidth: 140; implicitHeight: 50; radius: 25
                        color: Qt.rgba(1, 1, 1, 0.12); border.width: 1.5; border.color: "#93C5FD"
                        Text { anchors.centerIn: parent; text: "← Board"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 16 }
                        KidsTapFeedback { onTapped: screen.activeTab = "board" }
                    }
                    Rectangle {
                        visible: missionPanel.started
                        implicitWidth: 136; implicitHeight: 50; radius: 25
                        color: "#F59E0B"; border.width: 1.5; border.color: "#FEF08A"
                        Text { anchors.centerIn: parent; text: missionPanel.paused ? "▶ Resume" : "⏸ Pause"; color: "#0F172A"; font.bold: true; font.pixelSize: 15 }
                        KidsTapFeedback {
                            onTapped: if (screen.activeSession && screen.core && screen.core.juniorChallengeAction) {
                                screen.core.juniorChallengeAction(screen.activeSession.status === "paused" ? "resume" : "pause", { session_id: screen.activeSession.id })
                            }
                        }
                    }
                    Rectangle {
                        visible: missionPanel.started
                        implicitWidth: 148; implicitHeight: 50; radius: 25
                        color: Qt.rgba(0.94, 0.27, 0.27, 0.28); border.width: 1.5; border.color: "#FCA5A5"
                        Text { anchors.centerIn: parent; text: "✕ Stop Mission"; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                        KidsTapFeedback {
                            onTapped: if (screen.activeSession && screen.core && screen.core.juniorChallengeAction) {
                                screen.core.juniorChallengeAction("abandon", { session_id: screen.activeSession.id })
                            }
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Rectangle {
                        visible: !missionPanel.started && missionPanel.ch !== null
                        implicitWidth: 236; implicitHeight: 54; radius: 27
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#38BDF8" }
                            GradientStop { position: 1.0; color: "#2563EB" }
                        }
                        border.width: 2.5; border.color: "#E0F2FE"
                        Text { anchors.centerIn: parent; text: "🚀 START CHALLENGE"; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                        KidsTapFeedback {
                            onTapped: if (missionPanel.ch && screen.core && screen.core.juniorChallengeAction) {
                                screen.core.juniorChallengeAction("start", { challenge_id: missionPanel.ch.id })
                            }
                        }
                    }
                    Rectangle {
                        visible: missionPanel.ch !== null
                        implicitWidth: 268; implicitHeight: 54; radius: 27
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "#4ADE80" }
                            GradientStop { position: 1.0; color: "#16A34A" }
                        }
                        border.width: 2.5; border.color: "#DCFCE7"
                        Text { anchors.centerIn: parent; text: "🏆 COMPLETE CHALLENGE!"; color: "#052E16"; font.family: Theme.display; font.pixelSize: 18; font.bold: true }
                        KidsTapFeedback {
                            onTapped: {
                                if (!screen.core || !screen.core.juniorChallengeAction || !missionPanel.ch) return
                                const fields = (screen.activeSession && screen.activeSession.challenge_id === missionPanel.ch.id)
                                    ? { session_id: screen.activeSession.id }
                                    : { challenge_id: missionPanel.ch.id }
                                screen.core.juniorChallengeAction("complete", fields)
                            }
                        }
                    }
                }
            }
        }

        // ==================== TAB 3: MY ACHIEVEMENTS ====================
        Flickable {
            visible: screen.activeTab === "achievements"
            Layout.fillWidth: true; Layout.fillHeight: true
            contentWidth: width; contentHeight: achGrid.implicitHeight + 16; clip: true

            GridLayout {
                id: achGrid; width: parent.width; columns: 2; columnSpacing: 12; rowSpacing: 12
                Repeater {
                    model: screen.achievements
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool unlocked: Boolean(modelData.unlocked)
                        readonly property real pct: Math.min(1.0, Number(modelData.progress || 0) / Math.max(1, Number(modelData.target || 1)))
                        Layout.fillWidth: true; implicitHeight: 118; radius: 22
                        color: unlocked ? Qt.rgba(0.98, 0.80, 0.08, 0.22) : Qt.rgba(1, 1, 1, 0.07)
                        border.width: unlocked ? 2.5 : 1.5
                        border.color: unlocked ? "#FACC15" : Qt.rgba(1, 1, 1, 0.20)

                        RowLayout {
                            anchors.fill: parent; anchors.margins: 14; spacing: 14
                            ChallengeBadge {
                                Layout.preferredWidth: 78; Layout.preferredHeight: 78
                                iconKey: modelData.icon || "star"
                                accentColor: modelData.color || "#FACC15"
                                grayscaleLocked: !unlocked
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 5
                                RowLayout {
                                    Text { text: modelData.title || ""; color: unlocked ? "#FEF08A" : "#FFFFFF"; font.family: Theme.display; font.pixelSize: 20; font.bold: true; Layout.fillWidth: true }
                                    Rectangle {
                                        implicitHeight: 24; implicitWidth: unlocked ? 104 : 68; radius: 12
                                        color: unlocked ? "#22C55E" : Qt.rgba(1, 1, 1, 0.14)
                                        Text { anchors.centerIn: parent; text: unlocked ? "✓ UNLOCKED" : (modelData.progress + " / " + modelData.target); color: unlocked ? "#052E16" : "#E2E8F0"; font.bold: true; font.pixelSize: 11 }
                                    }
                                }
                                Text { text: modelData.description || ""; color: "#CBD5E1"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true }
                                Rectangle {
                                    Layout.fillWidth: true; height: 12; radius: 6; color: Qt.rgba(0, 0, 0, 0.35)
                                    Rectangle {
                                        width: Math.max(pct > 0 ? 12 : 0, parent.width * pct); height: parent.height; radius: 6
                                        color: unlocked ? "#FACC15" : (modelData.color || "#38BDF8")
                                    }
                                }
                            }
                        }
                        KidsTapFeedback {
                            onTapped: screen.speakOut(modelData.title + ". " + modelData.description + (unlocked ? " You unlocked this badge!" : (" You have " + modelData.progress + " out of " + modelData.target + "!")))
                        }
                    }
                }
            }
        }

        // ==================== TAB 4: REWARDS & COLLECTION ====================
        ColumnLayout {
            visible: screen.activeTab === "rewards"
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10

            RowLayout {
                Layout.fillWidth: true; spacing: 10
                Repeater {
                    model: [
                        { k: "cosmetic",   l: "✨ Cool Unlocks & Gear" },
                        { k: "real_world", l: "🎁 Real-World Dad Rewards" }
                    ]
                    delegate: Rectangle {
                        required property var modelData
                        readonly property bool sel: screen.rewardTab === modelData.k
                        implicitHeight: 38; implicitWidth: rtLbl.implicitWidth + 28; radius: 19
                        color: sel ? "#EC4899" : Qt.rgba(1, 1, 1, 0.10)
                        border.width: sel ? 2 : 1; border.color: sel ? "#FDE047" : Qt.rgba(1, 1, 1, 0.20)
                        Text { id: rtLbl; anchors.centerIn: parent; text: modelData.l; color: "#FFFFFF"; font.bold: true; font.pixelSize: 14 }
                        KidsTapFeedback { onTapped: screen.rewardTab = modelData.k }
                    }
                }
                Item { Layout.fillWidth: true }
                Text { text: "Spend stars — zero real money, zero lost streaks!"; color: "#93C5FD"; font.pixelSize: 13; font.bold: true }
            }

            Flickable {
                Layout.fillWidth: true; Layout.fillHeight: true
                contentWidth: width; contentHeight: rewGrid.implicitHeight + 16; clip: true
                GridLayout {
                    id: rewGrid; width: parent.width; columns: 2; columnSpacing: 12; rowSpacing: 12
                    Repeater {
                        model: screen.filteredRewards()
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool owned: Boolean(modelData.owned)
                            readonly property bool isEq: Boolean(modelData.equipped)
                            readonly property bool canAfford: screen.starBalance >= Number(modelData.cost_stars || 0)
                            Layout.fillWidth: true; implicitHeight: 118; radius: 22
                            color: isEq ? Qt.rgba(0.13, 0.77, 0.37, 0.24) : (owned ? Qt.rgba(0.49, 0.23, 0.93, 0.24) : Qt.rgba(1, 1, 1, 0.08))
                            border.width: isEq ? 2.5 : 1.5
                            border.color: isEq ? "#4ADE80" : (owned ? "#C4B5FD" : Qt.rgba(1, 1, 1, 0.22))

                            RowLayout {
                                anchors.fill: parent; anchors.margins: 12; spacing: 12
                                ChallengeBadge {
                                    Layout.preferredWidth: 74; Layout.preferredHeight: 74
                                    iconKey: modelData.icon || "star"
                                    accentColor: (modelData.preview && (modelData.preview.rim2 || modelData.preview.color || modelData.preview.body)) || "#FACC15"
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 4
                                    Text { text: modelData.title || ""; color: "#FFFFFF"; font.family: Theme.display; font.pixelSize: 18; font.bold: true; elide: Text.ElideRight; Layout.fillWidth: true }
                                    Text { text: modelData.description || ""; color: "#CBD5E1"; font.pixelSize: 12; wrapMode: Text.WordWrap; maximumLineCount: 2; Layout.fillWidth: true }
                                    RowLayout {
                                        spacing: 8
                                        Text {
                                            text: modelData.reward_type === "real_world"
                                                ? (modelData.pending_count > 0 ? ("⏳ " + modelData.pending_count + " waiting on Dad!") : "👨‍👦 Fulfilled by Dad")
                                                : String(modelData.slot || "").toUpperCase()
                                            color: "#FDE68A"; font.pixelSize: 11; font.bold: true
                                        }
                                        Item { Layout.fillWidth: true }
                                        Rectangle {
                                            implicitHeight: 34; implicitWidth: rewBtnLbl.implicitWidth + 24; radius: 17
                                            color: isEq ? "#22C55E" : (owned ? "#7C3AED" : (canAfford ? "#F59E0B" : Qt.rgba(1, 1, 1, 0.12)))
                                            border.width: 1.5; border.color: isEq ? "#DCFCE7" : (canAfford || owned ? "#FEF08A" : Qt.rgba(1, 1, 1, 0.22))
                                            Text {
                                                id: rewBtnLbl; anchors.centerIn: parent
                                                text: isEq ? "✓ Equipped"
                                                    : (owned ? "✨ Equip" : ("⭐ " + modelData.cost_stars + " Unlock"))
                                                color: (isEq || (!owned && canAfford)) ? "#052E16" : "#FFFFFF"
                                                font.bold: true; font.pixelSize: 13
                                            }
                                            KidsTapFeedback {
                                                onTapped: {
                                                    if (!screen.core || !screen.core.juniorChallengeAction) return
                                                    if (owned) {
                                                        screen.core.juniorChallengeAction("equip", { reward_id: modelData.id, equip: !isEq })
                                                    } else if (canAfford) {
                                                        screen.core.juniorChallengeAction("redeem", { reward_id: modelData.id })
                                                    } else {
                                                        const need = Number(modelData.cost_stars) - screen.starBalance
                                                        screen.showToast("Earn " + need + " more stars to unlock " + modelData.title + "!", false)
                                                        screen.speakOut("You need " + need + " more stars to unlock " + modelData.title + "!")
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // ==================== CELEBRATION OVERLAY (Respects Reduced Motion!) ====================
    Rectangle {
        visible: screen.celebrationOpen
        anchors.fill: parent; radius: 24; z: 40
        color: Qt.rgba(0.03, 0.05, 0.16, 0.92)

        // GPU-animated celebratory star confetti (disabled when reducedMotion is enabled!)
        Repeater {
            model: (!screen.reducedMotion && screen.celebrationOpen) ? 18 : 0
            delegate: Text {
                required property int index
                text: index % 3 === 0 ? "⭐" : (index % 3 === 1 ? "✨" : "🎉")
                font.pixelSize: 22 + (index % 3) * 8
                x: (index * 73) % Math.max(120, screen.width - 40)
                y: (index * 47) % Math.max(100, screen.height - 60)
                SequentialAnimation on y {
                    running: screen.celebrationOpen && !screen.reducedMotion
                    loops: Animation.Infinite
                    NumberAnimation { from: y - 16; to: y + 16; duration: 900 + (index % 4) * 200; easing.type: Easing.InOutSine }
                    NumberAnimation { from: y + 16; to: y - 16; duration: 900 + (index % 4) * 200; easing.type: Easing.InOutSine }
                }
            }
        }

        Rectangle {
            anchors.centerIn: parent; width: Math.min(parent.width - 80, 560); height: 340; radius: 30
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#312E81" }
                GradientStop { position: 1.0; color: "#0F172A" }
            }
            border.width: 3; border.color: "#FACC15"

            ColumnLayout {
                anchors.fill: parent; anchors.margins: 24; spacing: 12
                Text { Layout.alignment: Qt.AlignHCenter; text: screen.celebrationPendingApproval ? "📨" : "🏆"; font.pixelSize: 56 }
                Text { Layout.alignment: Qt.AlignHCenter; text: screen.celebrationTitle; color: "#FEF08A"; font.family: Theme.display; font.pixelSize: 30; font.bold: true }
                Text { Layout.alignment: Qt.AlignHCenter; Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: screen.celebrationSubtitle; color: "#E0F2FE"; font.pixelSize: 17; wrapMode: Text.WordWrap }
                Rectangle {
                    visible: screen.celebrationStars > 0
                    Layout.alignment: Qt.AlignHCenter; implicitWidth: 196; implicitHeight: 44; radius: 22; color: "#FACC15"
                    Text { anchors.centerIn: parent; text: "⭐ +" + screen.celebrationStars + " STARS!"; color: "#1E1B4B"; font.family: Theme.display; font.pixelSize: 22; font.bold: true }
                }
                Text {
                    visible: screen.celebrationBadges.length > 0
                    Layout.alignment: Qt.AlignHCenter
                    text: "🏅 NEW BADGE: " + (screen.celebrationBadges.length > 0 ? screen.celebrationBadges[0].title : "")
                    color: "#4ADE80"; font.pixelSize: 16; font.bold: true
                }
                Item { Layout.fillHeight: true }
                Rectangle {
                    Layout.alignment: Qt.AlignHCenter; implicitWidth: 210; implicitHeight: 50; radius: 25; color: "#22C55E"; border.width: 2; border.color: "#DCFCE7"
                    Text { anchors.centerIn: parent; text: "Awesome! Keep Going"; color: "#052E16"; font.bold: true; font.pixelSize: 17 }
                    KidsTapFeedback {
                        onTapped: {
                            screen.celebrationOpen = false
                            screen.activeTab = "board"
                            screen.selectedChallenge = null
                        }
                    }
                }
            }
        }
    }
}
