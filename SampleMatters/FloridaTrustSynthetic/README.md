# Florida Trust Synthetic Matter

This is an entirely fictional, non-copyrighted development fixture. Names, instruments, assets, transactions, values, evidence labels, and decisions are synthetic and have no relationship to real people or accounts.

The fixture exercises a Florida irrevocable non-unitrust annual accounting for 2025:

- opening cash, public equity, and a bond;
- interest and an ordinary entity distribution;
- an additional contribution;
- income/principal splits for regular trustee and advisory compensation;
- an insurance expense charged to income;
- a security purchase and sale with carrying-value relief and realized gain;
- income and principal beneficiary distributions; and
- ending assets with separate carrying and estimated current values.

Run from the repository root:

```powershell
python -m fiducia.cli build SampleMatters\FloridaTrustSynthetic
```

Expected result: all computational and fixture validations pass, no classification review flags remain, and a draft Summary plus Schedules A-E is written to `Output`. The output is not legally releasable until the rule pack and report language are approved by qualified Florida counsel.
