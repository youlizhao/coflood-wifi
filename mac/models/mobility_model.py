from math import sqrt

# modified MobilityModel
class MobilityModel(object):
    """Lightweight 2D mobility model storing id and position.

    FIXME: to move dev_id out of the class

    Args:
        dev_id (int): Sequentially generated device id.
        position (tuple[float, float]): (x, y) coordinates in meters.
    """
    # FIXME: to move dev_id out of the class
    def __init__(self, dev_id, position=(0.0, 0.0)): # sunxun: distance in meter?
        """Available for both RSU and OBU.

        state   0            1
        AP     idle         send
        User   idle         receive
        """
        self.dev_id = dev_id # sequntially gen~ed id
        self.position = position

    def calculate_distance(self, a, b):
        """Euclidean distance between two 2D points."""
        return sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)

    def get_distance_from(self, other):
        """Distance from this node to another node.

        Args:
            other (MobilityModel): The other node.

        Returns:
            float: Distance in meters.
        """
        other_position = other.position
        position = self.position
        return self.calculate_distance(position, other_position)
