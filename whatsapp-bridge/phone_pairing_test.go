package main

import (
	"context"
	"testing"
	"time"
)

func TestResolvePairPhoneKeepsOnlyDigits(t *testing.T) {
	t.Setenv("WHATSAPP_PHONE", " +91 98765-43210 ")
	if got := resolvePairPhone(); got != "919876543210" {
		t.Fatalf("resolvePairPhone() = %q, want %q", got, "919876543210")
	}
	t.Setenv("WHATSAPP_PHONE", "")
	if got := resolvePairPhone(); got != "" {
		t.Fatalf("resolvePairPhone() with no number = %q, want empty", got)
	}
}

func TestPhonePairingRetriesOnlyWhenEnabledAndUnpaired(t *testing.T) {
	now := time.Now()
	c := newConnectionManager(false)
	c.status.State = "logged_out"
	c.nextRetry = now.Add(-time.Second)

	if c.shouldRetryPhonePairingLocked(now) {
		t.Fatal("retried without phone pairing configured")
	}

	c.pairPhone = func(context.Context) {}
	if !c.shouldRetryPhonePairingLocked(now) {
		t.Fatal("did not retry an unpaired bridge with phone pairing configured")
	}

	c.status.State = "outdated"
	if c.shouldRetryPhonePairingLocked(now) {
		t.Fatal("retried while the client is outdated")
	}

	c.status.State = "logged_out"
	c.status.Paired = true
	if c.shouldRetryPhonePairingLocked(now) {
		t.Fatal("retried phone pairing for a paired bridge")
	}

	c.status.Paired = false
	c.phonePairRetries = maxPhonePairRetries
	if c.shouldRetryPhonePairingLocked(now) {
		t.Fatal("retried past maxPhonePairRetries")
	}
}
