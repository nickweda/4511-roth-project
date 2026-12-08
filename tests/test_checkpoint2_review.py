"""Ensure the independent review detects a changed saved tax result."""
import importlib.util
from pathlib import Path
import shutil
import pandas as pd
import pytest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('checkpoint2',ROOT/'scripts/prepare_checkpoint2.py')
review=importlib.util.module_from_spec(spec);spec.loader.exec_module(review)

def test_saved_case_review_and_rankings(tmp_path):
    ranking,summary=review.run(ROOT/'results/twelve_case_baseline',tmp_path/'report')
    assert len(ranking)==12 and summary['failed']==0
    assert (ranking.margin_dollars>0).all()
    assert ranking.loc[ranking.case=='C-H1','runner_up'].iloc[0]=='hold'

def test_review_detects_tampered_pa_tax(tmp_path):
    source=tmp_path/'source';source.mkdir()
    frame=pd.read_csv(ROOT/'results/twelve_case_baseline/comparison.csv')
    frame[frame['case']=='C-H1'].to_csv(source/'comparison.csv',index=False)
    (source/'annual_ledgers').mkdir()
    for strategy in ('hold','convert','gift'):
        p=ROOT/'results/twelve_case_baseline/annual_ledgers'/f'C-H1_{strategy}.csv'
        shutil.copy(p,source/'annual_ledgers'/p.name)
    path=source/'annual_ledgers/C-H1_hold.csv';ledger=pd.read_csv(path)
    ledger.loc[0,'state_income_tax']+=100;ledger.to_csv(path,index=False)
    with pytest.raises(AssertionError,match='PA owner gains tax'):
        review.run(source,tmp_path/'report')
