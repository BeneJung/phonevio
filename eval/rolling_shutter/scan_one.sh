#!/bin/zsh
# args: recording inject readout seed
n=$(basename $1); o="${S:?folder with the built final_check}/scan/${n}_i$2_r$3_s$4"
[ -f $o.cnt ] && exit 0
"${S:?folder with the built final_check}/final_check" "${D:?folder with the recordings (data/raw)}/$1" $o.txt inject=$2 readout=$3 seed=$4 | grep "fitting points" | sed 's/.*frames \([0-9]*\), located frames \([0-9]*\)/\1 \2/' > $o.cnt; rm -f $o.txt $o.txt.log $o.txt.fit
