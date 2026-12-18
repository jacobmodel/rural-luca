"""The review-queue rules, as pure functions of distances (metres) and classes.

A distance is NaN when nothing was found within the search radius, so "no match within r" is written
~(d <= r), which is true for NaN. Inputs are numpy arrays or pandas Series.

| Queue | Spot | Rule |
| a | address point in the county | no footprint (any size) within 30 m |
| b | footprint 40 m2+ touching the county | no address point within 30 m |
| l | lidar roof 40 m2+ | no footprint within 3 m and no address point within 30 m |
| e | FEMA Residential structure in the county | no address point within 30 m |
| p | address point | a footprint within 30 m, and the nearest FEMA structure within 30 m is not Residential, or none |
| m | queue a address | a model building within 30 m (not on a 40 m2+ footprint), no lidar roof or FEMA structure within 30 m |
"""
R = 30            # address match distance, m
LIDAR_FP = 3      # a lidar roof matches a footprint within 3 m
MIN_AREA = 40     # m2, footprints (queue b) and lidar roofs (queue l)
RESIDENTIAL = 'Residential'
HOME = ('home', 'likely home')


def no_match(d, r=R): return ~(d <= r)
def queue_a(d_fp): return no_match(d_fp)
def queue_b(d_addr): return no_match(d_addr)
def lidar_only(d_fp): return no_match(d_fp, LIDAR_FP)
def queue_l(d_fp, d_ad, area): return lidar_only(d_fp) & no_match(d_ad) & (area >= MIN_AREA)
def queue_p(d_fp, fe_kind): return (d_fp <= R) & (fe_kind != RESIDENTIAL)
def unchecked(d_fp, fe_kind):
    """Address points counted as homes without an AI check: at a footprint whose nearest FEMA structure is Residential."""
    return (d_fp <= R) & (fe_kind == RESIDENTIAL)
def model_only(model, d_lia, d_fe): return model & no_match(d_lia) & no_match(d_fe)
def fema_confirmed(fp, lidar, model): return fp | lidar | model
