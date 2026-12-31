package logger

import "testing"

func TestLocalTriage(t *testing.T) {
	if triage("GET", "/", "") != "unflagged" || triage("GET", "", "") != "unknown" {
		t.Fatal("unexpected decision")
	}
	if classifier.Version != 1 || len(classifier.Trees) != 1 {
		t.Fatal("expected V1")
	}
	if triage("GET", "/search?q=book%20title", "") != "review" {
		t.Fatal("expected human review")
	}
}
