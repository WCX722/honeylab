// HoneyLab: local defensive triage using the SR-BH2020-fix V1 classifier.
package logger

import (
	_ "embed"
	"encoding/json"
	"math"
	"unicode"
)

//go:embed srbh.json
var rawModel []byte

type modelData struct {
	Version   int
	Threshold float64
	Trees     [][][]float64
}

var classifier = func() modelData {
	var m modelData
	if err := json.Unmarshal(rawModel, &m); err != nil {
		panic(err)
	}
	return m
}()

func shape(s string) []float64 {
	var v [8]float64
	seen := make(map[rune]bool)
	n := 0
	for _, c := range s {
		if n >= 4096 {
			break
		}
		n++
		seen[c] = true
		switch c {
		case '/':
			v[1]++
		case '=':
			v[2]++
		case '&':
			v[3]++
		case '%':
			v[4]++
		}
		if unicode.IsDigit(c) {
			v[5]++
		}
		if !unicode.IsLetter(c) && !unicode.IsNumber(c) {
			v[6]++
		}
	}
	v[0] = math.RoundToEven(100*math.Log2(float64(1+n))) / 100
	v[7] = float64(len(seen))
	return v[:]
}

func triage(method, path, body string) string {
	if method == "" || len(path) == 0 || path[0] != '/' {
		return "unknown"
	}
	x := []float64{0, 0}
	if method == "GET" {
		x[0] = 1
	}
	if method == "POST" {
		x[1] = 1
	}
	x = append(x, shape(path)...)
	x = append(x, shape(body)...)
	total := 0.0
	for _, tree := range classifier.Trees {
		node := tree[0]
		for len(node) > 1 {
			branch := 2
			if x[int(node[0])] > node[1] {
				branch = 3
			}
			node = tree[int(node[branch])]
		}
		total += node[0]
	}
	if total >= classifier.Threshold*float64(len(classifier.Trees)) {
		return "review"
	}
	return "unflagged"
}
