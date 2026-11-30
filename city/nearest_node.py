"""
KD-tree: finds the intersection closest to a GPS point.

Why we need it: an emergency call gives a GPS location, but our
graph only knows intersections. We "snap" the point to the nearest one.

Checking every intersection takes O(n) time. A KD-tree splits the
points in half again and again (first by x, then by y, then x...),
so a search usually looks at only O(log n) points.
"""

from city.geo import to_flat_xy


class KDNode:
    def __init__(self, x, y, node_id, axis):
        self.x = x
        self.y = y
        self.node_id = node_id
        self.axis = axis      # 0 = this node splits by x, 1 = splits by y
        self.left = None      # points with smaller x (or y)
        self.right = None     # points with bigger x (or y)


def get_x(point):
    return point[0]


def get_y(point):
    return point[1]


# Builds the tree from a list of (x, y, node_id). Returns the root.
def build_tree(points, depth):
    if len(points) == 0:
        return None

    axis = depth % 2
    if axis == 0:
        points.sort(key=get_x)
    else:
        points.sort(key=get_y)

    middle = len(points) // 2
    x, y, node_id = points[middle]
    tree_node = KDNode(x, y, node_id, axis)
    tree_node.left = build_tree(points[:middle], depth + 1)
    tree_node.right = build_tree(points[middle + 1:], depth + 1)
    return tree_node


def squared_distance(x1, y1, x2, y2):
    return (x1 - x2) ** 2 + (y1 - y2) ** 2


class NearestNodeFinder:
    def __init__(self, graph):
        # All points are turned into flat meters around the first intersection.
        first_id = graph.all_node_ids()[0]
        self.origin_lat = graph.intersections[first_id].lat
        self.origin_lon = graph.intersections[first_id].lon
        self.nodes_checked = 0   # counts work done, for experiments

        points = []
        for node_id in graph.intersections:
            point = graph.intersections[node_id]
            x, y = to_flat_xy(point.lat, point.lon, self.origin_lat, self.origin_lon)
            points.append((x, y, node_id))
        self.root = build_tree(points, 0)

    # Returns the id of the intersection nearest to (lat, lon).
    def nearest(self, lat, lon):
        x, y = to_flat_xy(lat, lon, self.origin_lat, self.origin_lon)
        self.nodes_checked = 0
        best = {"node_id": None, "dist": float("inf")}
        self.search(self.root, x, y, best)
        return best["node_id"]

    def search(self, tree_node, x, y, best):
        if tree_node is None:
            return
        self.nodes_checked = self.nodes_checked + 1

        dist = squared_distance(x, y, tree_node.x, tree_node.y)
        if dist < best["dist"]:
            best["dist"] = dist
            best["node_id"] = tree_node.node_id

        # How far the query is from this node's splitting line.
        if tree_node.axis == 0:
            gap = x - tree_node.x
        else:
            gap = y - tree_node.y

        # Search the side the query is on first.
        if gap < 0:
            near_side = tree_node.left
            far_side = tree_node.right
        else:
            near_side = tree_node.right
            far_side = tree_node.left
        self.search(near_side, x, y, best)

        # Only search the other side if a closer point could be there,
        # i.e. the splitting line is closer than the best point so far.
        if gap * gap < best["dist"]:
            self.search(far_side, x, y, best)


# The slow but obviously-correct version, used to test the KD-tree.
def nearest_by_checking_all(graph, lat, lon):
    first_id = graph.all_node_ids()[0]
    origin_lat = graph.intersections[first_id].lat
    origin_lon = graph.intersections[first_id].lon
    x, y = to_flat_xy(lat, lon, origin_lat, origin_lon)

    best_id = None
    best_dist = float("inf")
    for node_id in graph.intersections:
        point = graph.intersections[node_id]
        px, py = to_flat_xy(point.lat, point.lon, origin_lat, origin_lon)
        dist = squared_distance(x, y, px, py)
        if dist < best_dist:
            best_dist = dist
            best_id = node_id
    return best_id
