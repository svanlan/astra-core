#pragma once
#include <QString>
#include <QRegularExpression>
namespace StopCommands {
inline bool matches(const QString &text) {
    static const QRegularExpression command(
        R"rx(^(?:(?:hey\s+)?astra[\s,.:!-]*)?(?:please\s+)?(?:stop(?:\s+(?:(?:fucking\s+)?(?:talking|speaking)|the\s+response))?|cancel(?:\s+(?:the\s+)?(?:response|speech))?|shut\s+(?:the\s+fuck\s+)?up|be\s+quiet|enough|fuck\s+off)(?:[\s,]+(?:please|now|astra))?[\s.!?,]*$)rx",
        QRegularExpression::CaseInsensitiveOption);
    return command.match(text.trimmed()).hasMatch();
}
}
