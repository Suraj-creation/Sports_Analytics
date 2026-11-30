# Doubles smash conversion and save pilot

The two Python modules consume the shot detector's existing rally events. Run the regression tests from this directory with `python -m pytest -q`.

On Rally 23, the detector reported a smash at frame 10960, an opposing return at 10999 and a further stroke at 11009. The conversion rule counted zero direct winners from one predicted attempt. The save rule flagged the opposing return. Three observed player tracks at the reply left difficulty unresolved. The reviewer marked the smash returned and the reply a defensive save by P2. The full-rally contact count was unchecked.

The save ranking uses image-space reach and depth from player poses. The thresholds are exploratory and this example evaluates a single exchange. The production annotation UI is maintained separately.
