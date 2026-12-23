#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
generated_dir=${1:-"$script_dir/generated/sw2xl_us"}
marker='DEFINE_REX_FUNC(sub_8819C710)'

source_file=$(grep -rlm1 --include='*_recomp.*.cpp' -F "$marker" "$generated_dir" 2>/dev/null | head -n 1 || true)
[[ -n "$source_file" ]] || { echo "Could not find $marker under $generated_dir." >&2; exit 1; }

perl -0777 -i -pe '
    my $marker = "DEFINE_REX_FUNC(sub_8819C710)";
    my @labels = qw(loc_8819C760 sub_8819C798 sub_88198C98 sub_8819F6D8 sub_8819F710 sub_8819D528 sub_8819AD00 sub_881A4040 sub_8819C7D0);
    my $start = index($_, $marker);
    my $end = index($_, "DEFINE_REX_FUNC(", $start + length($marker));
    $end = length($_) if $end < 0;
    my $function = substr($_, $start, $end - $start);
    # r10 holds the byte offset into the jump table (index * 4), not the index.
    my $changed = 0;
    for my $index (1 .. $#labels) {
        my $target = "REX_MUSTTAIL return $labels[$index](";
        my $old = "case ${index}:\n\t\t$target";
        my $scaled = $index * 4;
        my $new = "case ${scaled}:\n\t\t$target";
        next if index($function, $new) >= 0;
        die "The XL switch case for $labels[$index] no longer matches the expected output.\n"
            if index($function, $old) < 0;
        $function =~ s/\Q$old\E/$new/;
        $changed = 1;
    }
    substr($_, $start, $end - $start, $function) if $changed;
    print STDERR "Scaled XL dispatch cases at guest address 0x8819C758.\n" if $changed;
' "$source_file"
