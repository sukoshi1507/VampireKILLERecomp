#!/bin/sh
# Assemble les captures PREFIXE_*.ppm en une planche PREFIXE.png
ffmpeg -loglevel error -y -pattern_type glob -i "$1_*.ppm" -vf "tile=4x2" -frames:v 1 "$1.png"
