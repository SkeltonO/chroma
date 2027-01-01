#!/usr/bin/env python3
import sys
sys.path.insert(0, 'tools')
import check_transfer_contract as ctc

extra = ctc.extra_trims_counts()
print('Extra trims:', extra)
seq = ctc.enum_sequences(ctc.STAGE_INC.read_text(encoding='utf-8'), {})
for mode, names in seq.items():
    print(f'{mode}: {len(names)} params')
    print(f'  {names}')