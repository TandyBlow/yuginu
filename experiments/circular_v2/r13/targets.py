"""TargetMixin composed of placement and control-transfer mixins."""
from .targets_place import PlacementMixin
from .targets_ctrl import ControlMixin


class TargetMixin(PlacementMixin, ControlMixin):
    pass
