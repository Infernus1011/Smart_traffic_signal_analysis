/*
 * VANET Traffic Monitoring System - Traffic Controller (UDP)
 * C Implementation for Performance Comparison
 * 
 * Compile: gcc -o traffic_controller traffic_controller.c -lm
 * Run: ./traffic_controller [controller_id] [server_host] [server_port]
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <time.h>
#include <math.h>
#include <signal.h>
#include <pthread.h>

#define BUFFER_SIZE 4096

/* Packet Header Magic */
#define PACKET_HEADER 0x54465701  /* "TFW\1" */

/* Message Types */
#define MSG_REGISTER      1
#define MSG_TRAFFIC_DATA  2
#define MSG_COMMAND       3
#define MSG_ACK           4
#define MSG_ALERT         5

/* Signal States */
typedef enum {
    SIGNAL_GREEN,
    SIGNAL_YELLOW,
    SIGNAL_RED
} signal_state_t;

/* Packet Structure */
typedef struct {
    uint32_t header;
    uint16_t msg_type;
    uint16_t length;
    uint32_t seq_num;
    char payload[];
} __attribute__((packed)) packet_t;

/* Controller State */
typedef struct {
    char controller_id[32];
    char server_host[64];
    int server_port;
    int sockfd;
    struct sockaddr_in server_addr;
    
    signal_state_t current_signal;
    int signal_timer;
    int signal_duration[3];
    int current_signal_idx;
    
    int lane_queues[4];
    const char *lane_names[4];
    
    int running;
    uint32_t seq_num;
    
    pthread_mutex_t mutex;
} controller_state_t;

/* Global state */
controller_state_t ctrl_state;
int running = 1;

/* Initialize controller */
void init_controller(controller_state_t *state, const char *controller_id, 
                     const char *server_host, int server_port) {
    strncpy(state->controller_id, controller_id, 31);
    strncpy(state->server_host, server_host, 63);
    state->server_port = server_port;
    
    /* Signal timing: GREEN=30s, YELLOW=5s, RED=45s */
    state->signal_duration[SIGNAL_GREEN] = 30;
    state->signal_duration[SIGNAL_YELLOW] = 5;
    state->signal_duration[SIGNAL_RED] = 45;
    state->current_signal_idx = 0;
    state->current_signal = SIGNAL_RED;
    state->signal_timer = 0;
    
    state->lane_names[0] = "north";
    state->lane_names[1] = "south";
    state->lane_names[2] = "east";
    state->lane_names[3] = "west";
    
    for (int i = 0; i < 4; i++) {
        state->lane_queues[i] = rand() % 15;
    }
    
    state->running = 1;
    state->seq_num = 0;
    
    pthread_mutex_init(&state->mutex, NULL);
}

/* Create and send packet */
int send_packet(controller_state_t *state, int msg_type, const char *payload, int payload_len) {
    int packet_len = sizeof(packet_t) + payload_len;
    packet_t *packet = malloc(packet_len);
    
    packet->header = htonl(PACKET_HEADER);
    packet->msg_type = htons(msg_type);
    packet->length = htons(packet_len);
    packet->seq_num = htonl(state->seq_num++);
    memcpy(packet->payload, payload, payload_len);
    
    int sent = sendto(state->sockfd, packet, packet_len, 0,
                     (struct sockaddr*)&state->server_addr, sizeof(state->server_addr));
    
    free(packet);
    return sent;
}

/* Send traffic data */
void send_traffic_data(controller_state_t *state) {
    char json[512];
    char signal_str[16];
    
    switch (state->current_signal) {
        case SIGNAL_GREEN: strcpy(signal_str, "GREEN"); break;
        case SIGNAL_YELLOW: strcpy(signal_str, "YELLOW"); break;
        case SIGNAL_RED: strcpy(signal_str, "RED"); break;
    }
    
    int total_vehicles = 0;
    for (int i = 0; i < 4; i++) {
        total_vehicles += state->lane_queues[i];
    }
    
    double timestamp = (double)time(NULL);
    
    snprintf(json, sizeof(json),
            "%s,%.1f,%d,%.2f,%s",
            state->controller_id,
            timestamp,
            total_vehicles,
            (float)(total_vehicles * 2.5),
            signal_str);
    
    send_packet(state, MSG_TRAFFIC_DATA, json, strlen(json));
    
    printf("[%s] Sent: %d vehicles, %s signal\n", state->controller_id, total_vehicles, signal_str);
}

/* Simulate traffic */
void simulate_traffic(controller_state_t *state) {
    /* Update lane queues */
    for (int i = 0; i < 4; i++) {
        int change = (rand() % 9) - 3;  /* -3 to +5 */
        state->lane_queues[i] += change;
        
        if (state->lane_queues[i] < 0) state->lane_queues[i] = 0;
        
        /* Vehicles pass during green signal */
        if (state->current_signal == SIGNAL_GREEN) {
            int passed = rand() % 7 + 2;  /* 2-8 vehicles */
            state->lane_queues[i] = (state->lane_queues[i] > passed) ? 
                                     (state->lane_queues[i] - passed) : 0;
        }
    }
}

/* Update signal state */
void update_signal(controller_state_t *state, int delta_time) {
    state->signal_timer += delta_time;
    
    if (state->signal_timer >= state->signal_duration[state->current_signal_idx]) {
        state->signal_timer = 0;
        state->current_signal_idx = (state->current_signal_idx + 1) % 3;
        
        switch (state->current_signal_idx) {
            case 0: state->current_signal = SIGNAL_GREEN; break;
            case 1: state->current_signal = SIGNAL_YELLOW; break;
            case 2: state->current_signal = SIGNAL_RED; break;
        }
        
        const char *sig_name = (state->current_signal == SIGNAL_GREEN) ? "GREEN" :
                              (state->current_signal == SIGNAL_YELLOW) ? "YELLOW" : "RED";
        printf("[%s] Signal changed to %s\n", state->controller_id, sig_name);
    }
}

/* Handle command from server */
void handle_command(const char *payload) {
    char command[64];
    int adjustment;
    
    sscanf(payload, "%63s %d", command, &adjustment);
    
    if (strcmp(command, "ADJUST_TIMING") == 0) {
        printf("[%s] Adjusting timing by %d seconds\n", ctrl_state.controller_id, adjustment);
        for (int i = 0; i < 3; i++) {
            ctrl_state.signal_duration[i] += adjustment;
        }
    } else if (strcmp(command, "EMERGENCY") == 0) {
        printf("[%s] EMERGENCY MODE ACTIVATED!\n", ctrl_state.controller_id);
        ctrl_state.current_signal_idx = 0;
        ctrl_state.current_signal = SIGNAL_GREEN;
        ctrl_state.signal_timer = 0;
    }
}

/* Packet parser */
packet_t* parse_packet(const char *buffer, int len) {
    if (len < (int)sizeof(packet_t)) return NULL;
    
    packet_t *pkt = (packet_t*)buffer;
    if (ntohl(pkt->header) != PACKET_HEADER) return NULL;
    
    return pkt;
}

/* Receive thread */
void* receive_thread(void *arg) {
    char buffer[BUFFER_SIZE];
    struct sockaddr_in from_addr;
    socklen_t from_len = sizeof(from_addr);
    
    while (running) {
        int len = recvfrom(ctrl_state.sockfd, buffer, BUFFER_SIZE - 1, 0,
                          (struct sockaddr*)&from_addr, &from_len);
        
        if (len > 0) {
            buffer[len] = '\0';
            
            packet_t *pkt = parse_packet(buffer, len);
            if (pkt) {
                int msg_type = ntohs(pkt->msg_type);
                
                if (msg_type == MSG_COMMAND) {
                    handle_command(pkt->payload);
                } else if (msg_type == MSG_ALERT) {
                    printf("[ALERT] %s\n", pkt->payload);
                }
            }
        }
        
        usleep(10000);  /* 10ms */
    }
    
    return NULL;
}

/* Signal handler */
void signal_handler(int sig) {
    printf("\nShutting down...\n");
    running = 0;
}

/* Main */
int main(int argc, char *argv[]) {
    const char *controller_id = (argc > 1) ? argv[1] : "TSC-001";
    const char *server_host = (argc > 2) ? argv[2] : "localhost";
    int server_port = (argc > 3) ? atoi(argv[3]) : 8765;
    
    srand(time(NULL));
    
    /* Initialize */
    init_controller(&ctrl_state, controller_id, server_host, server_port);
    
    signal(SIGINT, signal_handler);
    signal(SIGTERM, signal_handler);
    
    /* Create socket */
    ctrl_state.sockfd = socket(AF_INET, SOCK_DGRAM, 0);
    if (ctrl_state.sockfd < 0) {
        perror("Socket creation failed");
        exit(EXIT_FAILURE);
    }
    
    /* Setup server address */
    memset(&ctrl_state.server_addr, 0, sizeof(ctrl_state.server_addr));
    ctrl_state.server_addr.sin_family = AF_INET;
    ctrl_state.server_addr.sin_port = htons(server_port);
    inet_pton(AF_INET, server_host, &ctrl_state.server_addr.sin_addr);
    
    /* Set timeout */
    struct timeval tv;
    tv.tv_sec = 1;
    tv.tv_usec = 0;
    setsockopt(ctrl_state.sockfd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    
    /* Register with server */
    char register_msg[128];
    snprintf(register_msg, sizeof(register_msg), "%s,%.1f", 
             controller_id, (double)time(NULL));
    
    send_packet(&ctrl_state, MSG_REGISTER, register_msg, strlen(register_msg));
    printf("[%s] Registered with server %s:%d\n", controller_id, server_host, server_port);
    
    /* Start receive thread */
    pthread_t recv_tid;
    pthread_create(&recv_tid, NULL, receive_thread, NULL);
    
    /* Main loop */
    time_t last_report = time(NULL);
    time_t last_update = time(NULL);
    
    while (running) {
        time_t now = time(NULL);
        
        /* Update signal state (every second) */
        if (now - last_update >= 1) {
            update_signal(&ctrl_state, now - last_update);
            simulate_traffic(&ctrl_state);
            last_update = now;
        }
        
        /* Send traffic data every 2 seconds */
        if (now - last_report >= 2) {
            send_traffic_data(&ctrl_state);
            last_report = now;
        }
        
        usleep(100000);  /* 100ms */
    }
    
    /* Cleanup */
    close(ctrl_state.sockfd);
    pthread_join(recv_tid, NULL);
    
    printf("[%s] Stopped\n", controller_id);
    
    return 0;
}
