"""Pure parts of the steps: the step list, the tagger's location pass and order, how an add was found."""
import pandas as pd

from rural_luca import pipeline
from rural_luca.steps import exports, tags


def test_select():
    names = lambda s: [x.name for x in s]
    assert 'buildable' not in names(pipeline.select()) and names(pipeline.select())[0] == 'overture'
    assert names(pipeline.select(start='exports', stop='rank')) == ['exports', 'adds', 'rank']
    assert names(pipeline.select(names=['sweep'])) == ['sweep']
    assert names(pipeline.select(start='single_unit', every=True)) == ['single_unit', 'buildable', 'sweep']


def test_how_found():
    assert exports.how_found('B12', '') == 'footprint, no address'
    assert exports.how_found('E3', 'B9;L2') == 'footprint, no address'
    assert exports.how_found('E3', 'L2') == 'lidar roof, no footprint or address'
    assert exports.how_found('L7', '') == 'lidar roof, no footprint or address'
    assert exports.how_found('E3', '') == 'FEMA only, no footprint or address'


def tagged():
    return pd.DataFrame(dict(key=['e1', 'e2', 'e3', 'e4', 'e5'], structure=['house', 'cabin', 'outbuilding', 'house', 'mobile home'],
                             lived_in=[5, 3, 1, 4, 5], luca_action=['add', 'add, check location', 'no action', 'add', 'add'],
                             confidence=['high', 'low', 'high', 'medium', 'medium'], note=['n1', 'n2', 'n3', 'n4', 'n5']))


def test_location_question_keys():
    B = pd.DataFrame(dict(key=['e1', 'e2', 'e3', 'e4', 'e5'], nearest_address_m=['45', '30', '40', '>100', '61']))
    assert tags.loc_keys(tagged(), B).key.tolist() == ['e1', 'e2']


def test_apply_location():
    L = pd.DataFrame(dict(key=['e1', 'e2', 'e3'], dot=['own', 'other', 'unsure'], note=['on its drive', 'neighbour', '']))
    T = tags.apply_location(tagged(), L)
    assert T.luca_action.tolist() == ['possible duplicate', 'add', 'no action', 'add', 'add']
    assert T.note[0] == 'n1 | Nearby address point: own (on its drive)' and T.note[3] == 'n4'


def test_order():
    # action, then lived-in (high first), then confidence, then the earlier rank
    T = tags.order(tagged().assign(old_rank=[5, 4, 3, 2, 1]))
    assert T.key.tolist() == ['e1', 'e5', 'e4', 'e2', 'e3'] and T.add_rank.tolist() == [1, 2, 3, 4, 5]
