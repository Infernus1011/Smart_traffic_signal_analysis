/*
 * VANET Traffic Monitoring System - Central Control Unit (UDP)
 * C Implementation for Performance Comparison
 * 
 * Compile: gcc -o central_server central_server.c -lpthread
 * Run: ./central_server [port]
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/ip.h>
#include <time.h>
#include <math.h>
#include <signal.h>

#define BUFFER_SIZE 4096
#define MAX_CONTROLLERS 100
#define MAX_HISTORY 1000

/* Packet Header Magic */
#define PACKET_HEADER 0x54465701  /* "TFW\1" */

/* Message Types */
#define MSG_REGISTER      1
#define MSG_TRAFFIC_DATA  2
#define MSG_COMMAND       3
#define MSG_ACK           4
#define MSG_ALERT         5

/* Packet Structure */
typedef struct {
    uint32_t header;
    uint16_t msg_type;
    uint16_t length;
    uint32_t seq_num;
    char payload[];
} __attribute__((packed)) packet_t;

/* Controller Status */
typedef struct {
    char controller_id[32];
    int connected;
    time_t last_update;
    int vehicle_count;
    float avg_wait_time;
    char signal_state[16];
    struct sockaddr_in addr;
} controller_t;

/* Traffic Data */
typedef struct {
    char controller_id[32];
    double timestamp;
    int vehicle_count;
    float avg_wait_time;
    char signal_state[16];
    int lane_queues[4];
} traffic_data_t;

/* Global State */
controller_t controllers[MAX_CONTROLLERS];
int controller_count = 0;
int sockfd;
int running = 1;

long total_packets = 0;
long total_bytes = 0;
time_t start_time;

/* Statistics */
typedef struct {
    long packets_sent;
    long packets_received;
    long packets_dropped;
    double min_latency;
    double max_latency;
    double avg_latency;
    double throughput_kbps;
} stats_t;

stats_t stats = {0, 0, 0, 999999, 0, 0, 0};
FILE *logfile = NULL;

/* Logging */
void log_msg(const char *level, const char *fmt, ...) {
    time_t now = time(NULL);
    char *time_str = ctime(&now);
    time_str[strlen(time_str)-1] = '\0';
    
    printf("[%s] %s: ", time_str, level);
    va_list args;
    va_start(args, fmt);
    vprintf(fmt, args);
    va_end(args);
    printf("\n");
}

#define LOG_INFO(...)  log_msg("INFO", __VA_ARGS__)
#define LOG_WARN(...)  log_msg("WARN", __VA_ARGS__)
#define LOG_ERROR(...) log_msg("ERROR", __VA_ARGS__)

/* Initialize controller */
void init_controller(controller_t *ctrl) {
    memset(ctrl, 0, sizeof(controller_t));
    strcpy(ctrl->signal_state, "UNKNOWN");
}

/* Find controller by ID */
controller_t* find_controller(const char *controller_id) {
    for (int i = 0; i < controller_count; i++) {
        if (strcmp(controllers[i].controller_id, controller_id) == 0) {
            return &controllers[i];
        }
    }
    return NULL;
}

/* Create and send packet */
int send_packet(int sockfd, struct sockaddr_in *dest, int msg_type, 
                uint32_t seq, const char *payload, int payload_len) {
    int packet_len = sizeof(packet_t) + payload_len;
    packet_t *packet = malloc(packet_len);
    
    packet->header = htonl(PACKET_HEADER);
    packet->msg_type = htons(msg_type);
    packet->length = htons(packet_len);
    packet->seq_num = htonl(seq);
    memcpy(packet->payload, payload, payload_len);
    
    int sent = sendto(sockfd, packet, packet_len, 0, 
                      (struct sockaddr*)dest, sizeof(struct sockaddr_in));
    
    free(packet);
    return sent;
}

/* Parse packet */
packet_t* parse_packet(const char *buffer, int len) {
    if (len < (int)sizeof(packet_t)) return NULL;
    
    packet_t *pkt = (packet_t*)buffer;
    
    if (ntohl(pkt->header) != PACKET_HEADER) return NULL;
    if (ntohs(pkt->length) != len) return NULL;
    
    return pkt;
}

/* Process REGISTER message */
void handle_register(const char *payload, struct sockaddr_in *client_addr) {
    char controller_id[32];
    double timestamp;
    
    sscanf(payload, "%31[^,],%lf", controller_id, &timestamp);
    
    controller_t *ctrl = find_controller(controller_id);
    if (!ctrl && controller_count < MAX_CONTROLLERS) {
        ctrl = &controllers[controller_count++];
        init_controller(ctrl);
        strncpy(ctrl->controller_id, controller_id, 31);
    }
    
    if (ctrl) {
        ctrl->connected = 1;
        ctrl->last_update = time(NULL);
        ctrl->addr = *client_addr;
        
        LOG_INFO("Registered controller: %s from %s:%d", 
                 controller_id, 
                 inet_ntoa(client_addr->sin_addr),
                 ntohs(client_addr->sin_port));
        
        /* Send ACK */
        char ack[128];
        snprintf(ack, sizeof(ack), "{\"status\":\"registered\",\"server_time\":%lf}", 
                 (double)time(NULL));
        send_packet(sockfd, client_addr, MSG_ACK, 0, ack, strlen(ack));
    }
}

/* Process TRAFFIC_DATA message */
void handle_traffic_data(const char *payload, struct sockaddr_in *client_addr) {
    traffic_data_t data;
    memset(&data, 0, sizeof(data));
    
    /* Simple JSON parsing */
    char controller_id[32];
    double timestamp;
    int vehicle_count;
    float avg_wait;
    char signal_state[16];
    
    sscanf(payload, "%31[^,],%lf,%d,%f,%15s", 
           controller_id, &timestamp, &vehicle_count, &avg_wait, signal_state);
    
    controller_t *ctrl = find_controller(controller_id);
    if (ctrl) {
        ctrl->last_update = time(NULL);
        ctrl->vehicle_count = vehicle_count;
        ctrl->avg_wait_time = avg_wait;
        strncpy(ctrl->signal_state, signal_state, 15);
        
        if (vehicle_count > 50) {
            LOG_WARN("CONGESTION ALERT: %s - %d vehicles!", controller_id, vehicle_count);
        }
    }
    
    total_packets++;
    total_bytes += strlen(payload);
}

/* Print dashboard */
void print_dashboard(FILE *logfile) {
    double elapsed = difftime(time(NULL), start_time);
    
    char dash_str[1024] = {0};
    char buffer[512] = {0};
    
    snprintf(buffer, sizeof(buffer), "\n[%s] Dashboard Update - Elapsed: %.1fs\n", 
             ctime(&(time_t){time(NULL)}), elapsed);
    strcat(dash_str, buffer);
    
    snprintf(buffer, sizeof(buffer), "Controllers: %d | Packets: %ld | Throughput: %.2f Kbps\n",
             controller_count, total_packets, (total_bytes * 8.0) / (1024 * fmax(elapsed, 0.001)));
    strcat(dash_str, buffer);
    
    for (int i = 0; i < controller_count; i++) {
        controller_t *ctrl = &controllers[i];
        const char *status = ctrl->connected ? "ONLINE" : "OFFLINE";
        
        snprintf(buffer, sizeof(buffer), "  %-12s %-8s %-10d %-8.1f %-8s\n",
                ctrl->controller_id, status, ctrl->vehicle_count,
                ctrl->avg_wait_time, ctrl->signal_state);
        strcat(dash_str, buffer);
    }
    
    printf("%s", dash_str);
    if (logfile) {
        fprintf(logfile, "%s", dash_str);
        fflush(logfile);
    }
}

/* Signal handler */
void signal_handler(int sig) {
    LOG_INFO("Shutting down...");
    running = 0;
}

/* Main server loop */
int main(int argc, char *argv[]) {
    int port = (argc > 1) ? atoi(argv[1]) : 8765;
    
    struct sockaddr_in server_addr, client_addr;
    socklen_t addr_len = sizeof(client_addr);
    char buffer[BUFFER_SIZE];
    
    /* Open log file */
    logfile = fopen("dashboard.log", "w");
    if (logfile) {
        printf("Logging to dashboard.log\n");
    }
    
    /* Initialize */
    start_time = time(NULL);
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);
    
    /* Create socket */
    sockfd = socket(AF_INET, SOCK_DGRAM, 0);
    if (sockfd < 0) {
        perror("Socket creation failed");
        exit(EXIT_FAILURE);
    }
    
    /* Allow port reuse */
    int opt = 1;
    setsockopt(sockfd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    
    /* Setup server address */
    memset(&server_addr, 0, sizeof(server_addr));
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = INADDR_ANY;
    server_addr.sin_port = htons(port);
    
    /* Bind */
    if (bind(sockfd, (struct sockaddr*)&server_addr, sizeof(server_addr)) < 0) {
        perror("Bind failed");
        close(sockfd);
        exit(EXIT_FAILURE);
    }
    
    LOG_INFO("Central Control Unit (C/UDP) started on port %d", port);
    
    /* Set socket timeout for non-blocking operations */
    struct timeval tv;
    tv.tv_sec = 1;
    tv.tv_usec = 0;
    setsockopt(sockfd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    
    int update_counter = 0;
    
    /* Main loop */
    while (running) {
        /* Receive data */
        int len = recvfrom(sockfd, buffer, BUFFER_SIZE - 1, 0,
                          (struct sockaddr*)&client_addr, &addr_len);
        
        if (len > 0) {
            buffer[len] = '\0';
            
            packet_t *pkt = parse_packet(buffer, len);
            if (pkt) {
                int msg_type = ntohs(pkt->msg_type);
                uint32_t seq = ntohl(pkt->seq_num);
                
                switch (msg_type) {
                    case MSG_REGISTER:
                        handle_register(pkt->payload, &client_addr);
                        break;
                        
                    case MSG_TRAFFIC_DATA:
                        handle_traffic_data(pkt->payload, &client_addr);
                        break;
                        
                    default:
                        LOG_WARN("Unknown message type: %d", msg_type);
                }
            }
        }
        
        /* Update dashboard periodically */
        update_counter++;
        if (update_counter >= 5) {
            print_dashboard(logfile);
            update_counter = 0;
        }
        
        /* Check for disconnected controllers */
        time_t now = time(NULL);
        for (int i = 0; i < controller_count; i++) {
            if (controllers[i].connected && 
                difftime(now, controllers[i].last_update) > 10) {
                controllers[i].connected = 0;
                LOG_INFO("Controller disconnected: %s", controllers[i].controller_id);
            }
        }
    }
    
    close(sockfd);
    if (logfile) {
        fclose(logfile);
    }
    LOG_INFO("Server stopped");
    
    return 0;
}
