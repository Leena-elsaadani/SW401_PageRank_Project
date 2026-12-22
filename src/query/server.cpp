#include "../sequential/graph.h"
#include "../sequential/pagerank.h"

#include <arpa/inet.h>
#include <cerrno>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <netinet/in.h>
#include <stdexcept>
#include <string>
#include <sys/socket.h>
#include <unistd.h>

namespace {
volatile std::sig_atomic_t stopping = 0;
void stop_server(int) { stopping = 1; }

bool send_all(int fd, const std::string& data) {
    std::size_t sent = 0;
    while (sent < data.size()) {
        const ssize_t n = send(fd, data.data() + sent, data.size() - sent, MSG_NOSIGNAL);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return false;
        sent += static_cast<std::size_t>(n);
    }
    return true;
}
}

int main(int argc, char** argv) {
    if (argc != 5 || std::string(argv[1]) != "--graph" || std::string(argv[3]) != "--port") {
        std::cerr << "Usage: pagerank_query_server --graph EDGE_FILE --port PORT\n";
        return 2;
    }
    try {
        const int port = std::stoi(argv[4]);
        if (port < 1 || port > 65535) throw std::invalid_argument("port out of range");
        sw401::sequential::Graph graph;
        graph.LoadFromEdgeList(argv[2]);
        const auto result = sw401::sequential::ComputePageRank(graph);

        const int listener = socket(AF_INET, SOCK_STREAM, 0);
        if (listener < 0) throw std::runtime_error(std::string("socket: ") + std::strerror(errno));
        int reuse = 1;
        setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));
        sockaddr_in address{};
        address.sin_family = AF_INET;
        address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        address.sin_port = htons(static_cast<std::uint16_t>(port));
        if (bind(listener, reinterpret_cast<sockaddr*>(&address), sizeof(address)) < 0 || listen(listener, 16) < 0) {
            const std::string reason = std::strerror(errno);
            close(listener);
            throw std::runtime_error("bind/listen: " + reason);
        }
        std::signal(SIGINT, stop_server);
        std::signal(SIGTERM, stop_server);
        std::cout << "READY 127.0.0.1:" << port << " vertices=" << result.ranks.size() << std::endl;
        while (!stopping) {
            const int client = accept(listener, nullptr, nullptr);
            if (client < 0) {
                if (errno == EINTR) continue;
                throw std::runtime_error(std::string("accept: ") + std::strerror(errno));
            }
            timeval timeout{5, 0};
            setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
            std::string request;
            char ch;
            bool complete = false;
            while (request.size() < 128) {
                const ssize_t n = recv(client, &ch, 1, 0);
                if (n <= 0) break;
                if (ch == '\n') { complete = true; break; }
                if (ch != '\r') request.push_back(ch);
            }
            if (!complete) send_all(client, "ERR incomplete or oversized request\n");
            else {
                std::size_t pos = 0;
                std::string verb, id_token, extra;
                auto next = [&]() {
                    while (pos < request.size() && request[pos] == ' ') ++pos;
                    const auto begin = pos;
                    while (pos < request.size() && request[pos] != ' ') ++pos;
                    return request.substr(begin, pos - begin);
                };
                verb = next(); id_token = next(); extra = next();
                if (verb != "GET" || id_token.empty() || !extra.empty()) send_all(client, "ERR expected GET <vertex_id>\n");
                else {
                    try {
                        std::size_t used = 0;
                        const auto id = std::stoull(id_token, &used);
                        if (used != id_token.size()) throw std::invalid_argument("invalid id");
                        if (id >= result.ranks.size()) send_all(client, "ERR vertex unavailable\n");
                        else send_all(client, "OK " + std::to_string(id) + " " + std::to_string(result.ranks[id]) + "\n");
                    } catch (...) { send_all(client, "ERR invalid vertex id\n"); }
                }
            }
            close(client);
        }
        close(listener);
    } catch (const std::exception& error) {
        std::cerr << "query server: " << error.what() << '\n';
        return 1;
    }
    return 0;
}
