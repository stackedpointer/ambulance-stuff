"""
KD-tree: finds the intersection closest to a GPS point.

Why: an emergency call gives a GPS location, but the graph only knows
intersections, so we "snap" the point to the nearest one.

Checking every intersection takes O(n) time. A KD-tree splits the points
in half again and again (first by x, then by y, then x...), so a search
usually looks at only O(log n) points.
"""

from city.geo import to_flat_xy


class KDNode:
    def __init__(self, x, y, node_id, axis):
        self.x = x
        self.y = y
        self.node_id = node_id
        self.axis = axis      # 0 = splits by x, 1 = splits by y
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
    points.sort(key=get_x if axis == 0 else get_y)
    middle = len(points) // 2
    x, y, node_id = points[middle]
    tree_node = KDNode(x, y, node_id, axis)
    tree_node.left = build_tree(points[:middle], depth + 1)
    tree_node.right = build_tree(points[middle + 1:], depth + 1)
    return tree_node


class NearestNodeFinder:
    def __init__(self, graph):
        # Points are turned into flat meters around the first intersection.
        first = graph.intersections[graph.all_node_ids()[0]]
        self.origin = (first.lat, first.lon)
        self.nodes_checked = 0   # work done by the last search (used by a test)
        points = []
        for node_id in graph.intersections:
            point = graph.intersections[node_id]
            x, y = to_flat_xy(point.lat, point.lon, self.origin[0], self.origin[1])
            points.append((x, y, node_id))
        self.root = build_tree(points, 0)

    # Id of the intersection nearest to (lat, lon).
    def nearest(self, lat, lon):
        x, y = to_flat_xy(lat, lon, self.origin[0], self.origin[1])
        self.nodes_checked = 0
        self.best_id = None
        self.best_distance = float("inf")
        self.search(self.root, x, y)
        return self.best_id

    def search(self, tree_node, x, y):
        if tree_node is None:
            return
        self.nodes_checked = self.nodes_checked + 1
        distance = (x - tree_node.x) ** 2 + (y - tree_node.y) ** 2
        if distance < self.best_distance:
            self.best_distance = distance
            self.best_id = tree_node.node_id

        # Distance from the query to this node's splitting line.
        gap = x - tree_node.x if tree_node.axis == 0 else y - tree_node.y
        near_side, far_side = (tree_node.left, tree_node.right) if gap < 0 else (tree_node.right, tree_node.left)
        self.search(near_side, x, y)
        # The other side can only hold a closer point if the line is closer than the best so far.
        if gap * gap < self.best_distance:
            self.search(far_side, x, y)
