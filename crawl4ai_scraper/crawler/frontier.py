
class URLFrontier:
    def __init__(self):
        self.visited = set()
        self.queue = []

    def add_url(self, url):
        if url not in self.visited and url not in self.queue:
            self.queue.append(url)

    def get_next_url(self):
        url = self.queue.pop(0)
        self.visited.add(url)
        return url

    def is_empty(self):
        return len(self.queue) == 0
