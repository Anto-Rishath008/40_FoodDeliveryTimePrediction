# Reproducing the independent research

This directory belongs to the local research branch. All results are secondary synthetic experiments. The submitted estimator, sealed evaluation and production workflow stay separate.

## Audit without fitting

From the worktree root, run `python -m pytest -q research/test_research.py` and `python research/audit.py`. These checks require the research records and source only. Use Python 3.12.2 with numpy 2.5.3, scipy 1.17.1, pandas 3.0.6, pyarrow 25.0.1, scikit-learn 1.9.1, lightgbm 4.7.0 and pytest 9.2.0. Development network comparisons used PyTorch 2.5.1+cu121. The locked challenger needs no PyTorch. Run Python with assertions enabled.

## Development replay

Use a separate fresh sparse worktree based on the frozen research commit `8fdcfab` with estimator/, research/, synth/generate.py, synth/split.py, protocol.json, .gitattributes and .gitignore. Copy only the original 500,000-row development orders to .work/dev.csv. The other input to data.py is the development-only training export with six SQL history columns. Both input SHA-256 values are recorded in parity.json. No live database, serving jobs or official future artifacts are needed. Keep caches local to each fresh replay.

```powershell
python research/data.py "$env:DEV_SQL_EXPORT"
python research/context.py
python research/pressure.py
python research/experiment.py full median release base_l1 base_l2
python research/experiment.py screen context_l1 context_fair context_huber
python research/experiment.py full context_l1
python research/experiment.py screen net_base net_full net_core net_small
python research/experiment.py full net_full lag_l1
python research/experiment.py screen spline_raw spline
python research/experiment.py full spline mix_equal spline_relative net_scale
python research/choose.py
python research/diagnose.py
```

Screened folds are cached once and included in full runs. The equal blend reuses the two component predictions. Time measurements vary by hardware and workload. In particular the within-margin speed rule is a record of the original selection. Preserve its fixed winner in any verification of the independent trial.

## Secondary trial provenance

The original run committed the preregistration at `4654df6`, then committed the chosen pipeline, evaluation scripts and development evidence at `8fdcfab`. Generation drew all three new populations through the pinned public simulator interface, changing only the preregistered seed. The separate forecast process read mature training labels and quote inputs. It wrote the three prediction digests in predictions.lock.json. A separate Git commit of that file preceded the only scoring call.

For a reproducibility audit, a fresh clean local research worktree at `8fdcfab` can repeat the following sequence independently of development replay. This reproduces already-opened data. It cannot be described as new confirmation.

```powershell
python research/secondary.py generate
python research/secondary.py forecast
git add research/predictions.lock.json
git commit -m "Record reproduction prediction digests"
python research/secondary.py score
```

The runner rejects existing receipts, a changed release subtree, a dirty checkout, main, mismatched input fingerprints and uncommitted predictions. Raw trial data, prediction arrays and scratch files remain ignored under .work/. This uses separate processes and file allowlists in code on one machine. There is no operating-system privilege separation. Do not tune on a replay.
