package main

import (
	"context"
	"fmt"
	"os"
	"strings"

	"go.mau.fi/whatsmeow"
	waLog "go.mau.fi/whatsmeow/util/log"
)

// resolvePairPhone returns WHATSAPP_PHONE reduced to ASCII digits, so
// "+91 98765-43210" becomes "919876543210". Empty means phone-number linking
// is off and only QR codes are offered, exactly as before.
func resolvePairPhone() string {
	var b strings.Builder
	for _, r := range os.Getenv("WHATSAPP_PHONE") {
		if r >= '0' && r <= '9' {
			b.WriteRune(r)
		}
	}
	return b.String()
}

// configurePhonePairing turns on WhatsApp's "Link with phone number instead"
// flow when WHATSAPP_PHONE is set. It exists for headless hosts (a cloud
// container, for example), where the only screen is the phone being linked and
// a QR code printed to the logs can't be scanned. Each linking attempt prints
// one PAIRING CODE line; connectionManager starts a new attempt, with a new
// code, when one expires.
func configurePhonePairing(connection *connectionManager, logger waLog.Logger) {
	phone := resolvePairPhone()
	if phone == "" {
		return
	}
	logger.Infof("Phone-number linking enabled for the number ending in %s (WHATSAPP_PHONE)", lastDigits(phone, 4))
	connection.pairPhone = func(ctx context.Context) {
		// The display name must look like "Browser (OS)" or WhatsApp rejects it.
		code, err := connection.client.Load().PairPhone(ctx, phone, true, whatsmeow.PairClientChrome, "Chrome (Linux)")
		if err != nil {
			logger.Errorf("Could not get a WhatsApp pairing code for the number ending in %s: %v", lastDigits(phone, 4), err)
			return
		}
		fmt.Printf("PAIRING CODE: %s\n", code)
		fmt.Println("  In WhatsApp: Linked devices > Link a device > Link with phone number instead, then type the code.")
		fmt.Println("  It expires in about 2 minutes; a new code appears here automatically.")
	}
}

// lastDigits returns the last n characters of s, for logging a phone number
// without printing all of it.
func lastDigits(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[len(s)-n:]
}
