#!/usr/bin/env bash
# 현재 터미널의 16색 팔레트 미리보기
names=(black red green yellow blue magenta cyan white)
for i in 0 1 2 3 4 5 6 7; do
  printf "\e[3%dm%-8s\e[0m \e[9%dm%-8s\e[0m \e[4%dm   \e[10%dm   \e[0m\n" $i "${names[$i]}" $i "bright" $i $i
done
printf "\n\e[1m굵게 Bold\e[0m  \e[3m기울임 Italic\e[0m  \e[4m밑줄 Underline\e[0m  \e[7m반전 Reverse\e[0m\n"
