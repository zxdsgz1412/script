#!/bin/bash
# Subdirectory rename helper
# Shell helper for renaming folders or files by directory prefix.
# Original txt: file.txt


for dir in */; do
    dirname=$(basename "$dir")
    i=1
    for file in "$dir"*; do
        if [ -f "$file" ]; then
            ext="${file##*.}"
            newname="${dirname}_${i}.${ext}"
            mv "$file" "$dir$newname"
            ((i++))
        fi
    done
done



for d in */; do
    name=$(basename "$d")
    for f in "$d"*; do
        [ -f "$f" ] && mv "$f" "$d$name.${f##*.}"
    done
done
