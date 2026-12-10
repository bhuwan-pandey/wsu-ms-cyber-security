/*
 * client.c
 *
 * TCP client for the Data Communications socket-programming.
 *
 * The client connects to the server using either an IPv4 address or a
 * hostname, accepts a service request from the user, sends that request,
 * receives the server's result, and stores it locally.
 *
 * Supported requests:
 *      toUpper <file>
 *      count <character> <file>
 *
 * The server identifies the required output file in its response:
 *      RESULT fileUpper.txt
 *      RESULT fileChar.txt
 *
 * This program intentionally keeps the user interface command-line based,
 * matching the style of the assignment's supplied sample client.
 */

#include <errno.h>
#include <netdb.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

/* size of the temporary network buffer. */
#define BUFFER_SIZE 4096

/* maximum request length accepted from the user. */
#define MAX_REQUEST 1024

/* maximum result size that can be stored locally. */
#define MAX_RESULT (1024 * 1024)

/*
 * error_exit()
 *
 * prints the reason for the most recent systemcall failure and exits.
 */
static void error_exit(const char *message)
{
    perror(message);
    exit(EXIT_FAILURE);
}

/*
 * send_all() because send() may transmit fewer bytes than requested. this helper keeps sending
 * until the complete request has reached the server.
 */
static int send_all(int socket_fd, const void *data, size_t length)
{
    const char *buffer = (const char *)data;
    size_t total_sent = 0;

    while (total_sent < length)
    {
        ssize_t sent = send(
            socket_fd,
            buffer + total_sent,
            length - total_sent,
            0
        );
        if (sent < 0)
        {
            if (errno == EINTR)
                continue;

            return -1;
        }
        if (sent == 0)
            return -1;
        total_sent += (size_t)sent;
    }
    return 0;
} 

/*
 * receive_line()
 * obviously reads a newline/terminated line from the server.
 * the server uses a line for its response header, so this function is used
 * to read `RESULT fileUpper.txt` or `ERROR <message>`.
 */
static int receive_line(
    int socket_fd,
    char *line,
    size_t line_size
)
{
    size_t used = 0;
    while (used + 1 < line_size)
    {
        char character;
        ssize_t received = recv(socket_fd, &character, 1, 0);
        if (received < 0)
        {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (received == 0)
            return -2;
        if (character == '\n')
        {
            line[used] = '\0';
            return (int)used;
        }
        if (character != '\r')
            line[used++] = character;
    }
    line[used] = '\0';
    return -3;
}

/*
 * receive_result() reads the response header and then receives the result body until the
 * server closes the connection. on success, the function returns 0 and fills result/result_length/output_filename.
 * and a server ERROR response is reported to the user and returns -2.
 */
static int receive_result(
    int socket_fd,
    char *output_filename,
    size_t output_filename_size,
    char **result,
    size_t *result_length
)
{
    char header[512];
    int header_length = receive_line(
        socket_fd,
        header,
        sizeof(header)
    );
    if (header_length < 0)
    {
        fprintf(stderr, "ERROR: failed to receive server response.\n");
        return -1;
    }
    if (strncmp(header, "ERROR ", 6) == 0)
    {
        printf("Server: %s\n", header + 6);
        return -2;
    }
    char filename[MAX_REQUEST];
    if (sscanf(header, "RESULT %1023s", filename) != 1)
    {
        fprintf(stderr, "ERROR: invalid response header from server.\n");
        return -1;
    }
    if (strlen(filename) >= output_filename_size)
    {
        fprintf(stderr, "ERROR: output filename is too long.\n");
        return -1;
    }
    strncpy(
        output_filename,
        filename,
        output_filename_size
    );
    output_filename[output_filename_size - 1] = '\0';

    /*
     * start with a dynamically allocated result buffer. it grows when more
     * bytes arrive. this avoids assuming that recv() returns the whole file.
     */
    size_t capacity = BUFFER_SIZE;
    char *buffer = malloc(capacity);
    if (buffer == NULL)
    {
        fprintf(stderr, "ERROR: unable to allocate result buffer.\n");
        return -1;
    }
    size_t used = 0;
    while (1)
    {
        char network_buffer[BUFFER_SIZE];
        ssize_t received = recv(
            socket_fd,
            network_buffer,
            sizeof(network_buffer),
            0
        );
        if (received < 0)
        {
            if (errno == EINTR)
                continue;
            free(buffer);
            fprintf(stderr, "ERROR: failed while receiving result.\n");
            return -1;
        }
        if (received == 0)
            break;  /* server closed the connection: result is complete. */
        if (used + (size_t)received > MAX_RESULT)
        {
            free(buffer);
            fprintf(stderr, "ERROR: server result is too large.\n");
            return -1;
        }
        if (used + (size_t)received + 1 > capacity)
        {
            size_t new_capacity = capacity;
            while (used + (size_t)received + 1 > new_capacity)
                new_capacity *= 2;

            char *expanded = realloc(buffer, new_capacity);

            if (expanded == NULL)
            {
                free(buffer);
                fprintf(stderr, "ERROR: unable to expand result buffer.\n");
                return -1;
            }
            buffer = expanded;
            capacity = new_capacity;
        }
        memcpy(
            buffer + used,
            network_buffer,
            (size_t)received
        );
        used += (size_t)received;
    }
    buffer[used] = '\0';
    *result = buffer;
    *result_length = used;
    return 0;
}

/*
 * write_output_file()
 *
 * it stores the server's returned information in the filename specified by
 * the server response.
 */
static int write_output_file(
    const char *filename,
    const char *data,
    size_t length
)
{
    FILE *file = fopen(filename, "wb");
    if (file == NULL)
        return -1;
    size_t written = fwrite(data, 1, length, file);
    if (fclose(file) != 0 || written != length)
        return -1;
    return 0;
}

/*
 * validate_request()
 *
 * it performs client side syntax validation before a request is sent.
 * and our supported forms are:
 *      toUpper <file>
 *      count <char> <file>
 *
 * But the thing is client side validation improves only the user experience, while the server
 * performs its own validation because network input must never be trusted.
 *
 * return values are 0 and -1 for valid and invalid respectively.
 */
static int validate_request(const char *request)
{
	// self explanatory
    char command[32];
    char argument1[MAX_REQUEST];
    char argument2[MAX_REQUEST];
    char extra[32];

    int fields = sscanf(
        request,
        "%31s %1023s %1023s %31s",
        command,
        argument1,
        argument2,
        extra
    );
    if (fields == 2 && strcmp(command, "toUpper") == 0)
        return 0;
    if (fields == 3 &&
        strcmp(command, "count") == 0 &&
        strlen(argument1) == 1)
    {
        return 0;
    }
    return -1;
}

int main(int argc, char *argv[])
{
    int socket_fd;
    int port_number;
    struct sockaddr_in server_address;

    /*
     * client receives the server address (IP address or hostname) and 
	 * port number as command line parameters.
     * i.e. ./client <server-IP-address-or-hostname> <port-number>
     */
    if (argc != 3)
    {
        fprintf(
            stderr,
            "Usage: %s <server-IP-address-or-hostname> <port-number>\n",
            argv[0]
        );
        return EXIT_FAILURE;
    }
    port_number = atoi(argv[2]);
    if (port_number <= 0 || port_number > 65535)
    {
        fprintf(stderr, "ERROR: port must be between 1 and 65535.\n");
        return EXIT_FAILURE;
    }

    // create an IPv4 TCP socket.
    socket_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (socket_fd < 0)
        error_exit("ERROR opening socket");
    memset(&server_address, 0, sizeof(server_address));
    server_address.sin_family = AF_INET;
    server_address.sin_port = htons((uint16_t)port_number);

    /*
     * gethostbyname() accepts either a hostname such as "localhost" or an
     * IPv4 address represented as text.
     */
    struct hostent *server = gethostbyname(argv[1]);
    if (server == NULL)
    {
        fprintf(stderr, "ERROR: unable to resolve host '%s'.\n", argv[1]);
        close(socket_fd);
        return EXIT_FAILURE;
    }
    if (server->h_addrtype != AF_INET || server->h_length <= 0)
    {
        fprintf(stderr, "ERROR: resolved address is not IPv4.\n");
        close(socket_fd);
        return EXIT_FAILURE;
    }
    memcpy(
        &server_address.sin_addr,
        server->h_addr,
        (size_t)server->h_length
    );

    // connect() performs the TCP three-way handshake with the server
    if (connect(
            socket_fd,
            (struct sockaddr *)&server_address,
            sizeof(server_address)) < 0)
    {
        close(socket_fd);
        error_exit("ERROR connecting");
    }
    printf(
        "Connected to %s on port %d.\n",
        argv[1],
        port_number
    );
    printf(
        "\nEnter a request:\n"
        "  toUpper <file>\n"
        "  count <char> <file>\n"
        "> "
    );

    char request[MAX_REQUEST];
    if (fgets(request, sizeof(request), stdin) == NULL)
    {
        close(socket_fd);
        fprintf(stderr, "ERROR: unable to read request from stdin.\n");
        return EXIT_FAILURE;
    }

    /*
     * remove the newline added by fgets(). The client then adds exactly one
     * protocol newline below.
     */
    request[strcspn(request, "\r\n")] = '\0';
    if (validate_request(request) != 0)
    {
        fprintf(
            stderr,
            "Invalid request. Use: toUpper <file> or count <char> <file>.\n"
        );
        close(socket_fd);
        return EXIT_FAILURE;
    }
    size_t request_length = strlen(request);
    // our tcp request delimiter: '\n'.
    if (request_length + 1 >= sizeof(request))
    {
        close(socket_fd);
        fprintf(stderr, "ERROR: request is too long.\n");
        return EXIT_FAILURE;
    }
    request[request_length] = '\n';
    request[request_length + 1] = '\0';
    if (send_all(socket_fd, request, request_length + 1) != 0)
    {
        close(socket_fd);
        error_exit("ERROR writing to socket");
    }

    char output_filename[MAX_REQUEST];
    char *result = NULL;
    size_t result_length = 0;
    int response_status = receive_result(
        socket_fd,
        output_filename,
        sizeof(output_filename),
        &result,
        &result_length
    );
    close(socket_fd);
    if (response_status == -2)
        return EXIT_FAILURE;
    if (response_status != 0)
        return EXIT_FAILURE;
    if (write_output_file(
            output_filename,
            result,
            result_length) != 0)
    {
        free(result);
        fprintf(
            stderr,
            "ERROR: unable to write output file '%s'.\n",
            output_filename
        );
        return EXIT_FAILURE;
    }
    printf(
        "Result received successfully and stored in %s.\n",
        output_filename
    );
    free(result);
    return EXIT_SUCCESS;
}
