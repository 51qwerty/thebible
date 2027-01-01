#!/bin/bash
# fetch.sh id outdir first last
id=$1; out=$2
seq $3 $4 | xargs -P 8 -I{} sh -c 'f='"$out"'/{}.jpg; for t in 1 2 3 4; do [ -s $f ] && file $f | grep -q JPEG && exit 0; curl -sS -L --max-time 180 "https://iiif.archive.org/iiif/'"$id"'\${}/full/max/0/default.jpg" -o $f; sleep 2; done'
echo done $(ls $out | wc -l)
