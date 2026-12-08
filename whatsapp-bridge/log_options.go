package main

import (
	"os"
	"strings"
)

// resolveLogLevel returns WHATSAPP_LOG_LEVEL (DEBUG, INFO, WARN or ERROR) for
// the bridge's client logger. Unset or unknown values keep the long-standing
// DEBUG default; hosted deployments can lower it to keep logs readable.
func resolveLogLevel() string {
	switch v := strings.ToUpper(strings.TrimSpace(os.Getenv("WHATSAPP_LOG_LEVEL"))); v {
	case "DEBUG", "INFO", "WARN", "ERROR":
		return v
	default:
		return "DEBUG"
	}
}

// logMessageText controls whether the text of each message is echoed to the
// logs. It stays on by default; a hosted deployment, whose logs are kept by
// the provider, can set WHATSAPP_LOG_MESSAGE_TEXT=false.
var logMessageText = getEnvBool("WHATSAPP_LOG_MESSAGE_TEXT", true)
