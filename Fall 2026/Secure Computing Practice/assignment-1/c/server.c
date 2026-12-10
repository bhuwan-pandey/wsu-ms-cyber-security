/*
 * server.c
 *
 * TCP server for the Data Communications socket-programming.
 *
 * The server accepts a client request, performs one of two file services,
 * and returns the result over the same TCP connection:
 *
 *      toUpper <file>
 *      count <character> <file>
 *
 * The client stores a successful result in the output file named by the
 * server response:
 *
 *      fileUpper.txt   - result of the toUpper service
 *      fileChar.txt    - result of the count service
 *
 * Design notes:
 *  a) TCP is a byte stream, so the request is terminated by '\n'.
 *  b) A client connection is handled completely before the server accepts
 *    the next client. This satisfies the requested sequential testing
 *    requirement without adding unnecessary process/thread complexity.
 *  c) The server uses the supplied filename directly to keep it simple as possible.
 */

#include <arpa/inet.h>
#include <ctype.h>
#include <errno.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

/* maximum amount of data handled in one operation. */
#define BUFFER_SIZE 4096

/* maximum filename length accepted from a client. */
#define MAX_FILENAME 255

/* maximum request line length, excluding the terminating '\0'. */
#define MAX_REQUEST 1024

/* maximum result size returned to a client. */
#define MAX_RESULT (1024 * 1024)

/*
 * error_exit()
 *
 * It prints an OS error message and terminates the server.
 * perror() is useful here because socket related calls normally set errno.
 */
static void error_exit(const char *message)
{
    perror(message);
    exit(EXIT_FAILURE);
}

/*
 * send_all()
 *
 * because send() is allowed to transmit fewer bytes than requested. This helper
 * keeps calling send() until every byte has been transmitted.
 * returning 0 means success, while -1 means the connection could not be used.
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
 * receive_request()
 *
 * It reads a single newline terminated request from the TCP connection.
 *
 * We cannot assume that one recv() call equals one application message as 
 * TCP provides an ordered byte stream, not message boundaries. Reading
 * until '\n' gives our small application protocol a clear request boundary.
 *
 * Return values:
 *   >= 0 : number of characters received
 *   -2   : request exceeded MAX_REQUEST
 *   -3   : client closed the connection before sending a request
 */
static int receive_request(int socket_fd, char *request, size_t request_size)
{
    size_t used = 0;
    while (used + 1 < request_size)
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
            return -3;
        if (character == '\n')
        {
            request[used] = '\0';
            return (int)used;
        }
        if (character != '\r')
            request[used++] = character;
    }
    request[used] = '\0';
    return -2;
}

/*
 * read_file() 
 * it loads an input file into memory.
 *
 * Binary mode is used so the server treats the input as bytes. This is
 * especially useful for the count operation and avoids platform specific
 * text mode translation.
 *
 * on success, *contents contains a malloc'd buffer and *length contains the number of bytes read.
 * also, the caller owns the returned buffer and must free() it.
 *
 * our return values are 0 on success, -1 on file/read error, -2 if file is larger than
 * MAX_RESULT - 1, and -3 for memory allocation or other processing error.
 */
static int read_file(
    const char *filename,
    char **contents,
    size_t *length
)
{
    FILE *file = fopen(filename, "rb");
    if (file == NULL)
        return -1;
    if (fseek(file, 0, SEEK_END) != 0)
    {
        fclose(file);
        return -1;
    }
    long file_size = ftell(file);
    if (file_size < 0 || (unsigned long)file_size > MAX_RESULT - 1)
    {
        fclose(file);
        return -2;
    }
    rewind(file);
    char *buffer = malloc((size_t)file_size + 1);
    if (buffer == NULL)
    {
        fclose(file);
        return -3;
    }
    size_t bytes_read = fread(buffer, 1, (size_t)file_size, file);
    if (ferror(file))
    {
        free(buffer);
        fclose(file);
        return -1;
    }
    buffer[bytes_read] = '\0';
    fclose(file);
    *contents = buffer;
    *length = bytes_read;
    return 0;
}

/*
 * perform_to_upper()
 *
 * it reads the requested file and converts every character for which the C
 * library provides an uppercase equivalent but non-alphabetic bytes remain
 * unchanged.
 *
 * the result stays in memory until handle_client() sends it to the client.
 */
static int perform_to_upper(
    const char *filename,
    char **result,
    size_t *result_length
)
{
    char *contents = NULL;
    size_t length = 0;
    int status = read_file(filename, &contents, &length);
    if (status != 0)
        return status;
    for (size_t i = 0; i < length; ++i)
    {
        /*
         * casting here through unsigned char is important because the <ctype.h>
         * functions require either EOF or an unsigned char value.
         */
        contents[i] = (char)toupper((unsigned char)contents[i]);
    }
    *result = contents;
    *result_length = length;
    return 0;
}

/*
 * perform_count()
 *
 * counts exact byte matches for the supplied character. e.g. count a intext1.txt
 * counts lowercase 'a'. Uppercase 'A' is a different byte and therefore
 * is not included in that count of course.
 *
 * the returned text is intentionally simple here as per guidelines.
 */
static int perform_count(
    const char *filename,
    char character,
    char **result,
    size_t *result_length
)
{
    FILE *file = fopen(filename, "rb");
    if (file == NULL)
        return -1;
    unsigned long long count = 0;
    int current;
    while ((current = fgetc(file)) != EOF)
    {
        if ((unsigned char)current == (unsigned char)character)
            ++count;
    }
    if (ferror(file))
    {
        fclose(file);
        return -1;
    }
    fclose(file);
    char buffer[128];
    int written = snprintf(
        buffer,
        sizeof(buffer),
        "Character '%c' occurs %llu times.\n",
        character,
        count
    );
    if (written < 0 || (size_t)written >= sizeof(buffer))
        return -3;
    *result = malloc((size_t)written + 1);
    if (*result == NULL)
        return -3;
    memcpy(*result, buffer, (size_t)written + 1);
    *result_length = (size_t)written;
    return 0;
}

/*
 * parse_request()
 *
 * it separates the textual request into its command, optional character,
 * and filename.
 *
 * Usual supported forms:
 *      toUpper <filename>
 *      count <character> <filename>
 *
 * A separate sscanf() pattern is used for each command. This is deliberate because 
 * trying to parse both forms with one pattern containing %c can accidentally
 * consume the first character of a filename as the count character. yeah :D
 *
 * the return values are 1 for toUpper request, 2 for count request, and -1 for invalid request.
 */
static int parse_request(
    const char *request,
    char *command,
    size_t command_size,
    char *filename,
    size_t filename_size,
    char *character
)
{
    char argument1[MAX_FILENAME + 1];
    char argument2[MAX_FILENAME + 1];
    char extra[32];

    /*
     * parse toUpper <filename>
     * the third token is captured in 'extra' only to make sure a request
     * containing additional arguments is rejected.
     */
    int fields = sscanf(
        request,
        "%31s %255s %31s",
        command,
        argument1,
        extra
    );
    if (fields == 2 && strcmp(command, "toUpper") == 0)
    {
        if (strlen(argument1) >= filename_size)
            return -1;
        strncpy(filename, argument1, filename_size);
        filename[filename_size - 1] = '\0';
        return 1;
    }

    /*
     * parses count <character> <filename>
     * the "character" must be exactly one character long. :P
     */
    fields = sscanf(
        request,
        "%31s %255s %255s %31s",
        command,
        argument1,
        argument2,
        extra
    );
    if (fields == 3 && strcmp(command, "count") == 0)
    {
        if (strlen(argument1) != 1 || strlen(argument2) >= filename_size)
            return -1;
        *character = argument1[0];
        strncpy(filename, argument2, filename_size);
        filename[filename_size - 1] = '\0';
        return 2;
    }

    /*
     * command_size is retained in the function interface to make the buffer
     * ownership/size relationship explicit as the sscanf() width already
     * protects the command buffer in this implementation.
     */
    (void)command_size;
    return -1;
}

/*
 * send_error_response()
 *
 * just sends a small, human readable error message using the application level
 * response format `ERROR <message>\n`.
 */
static void send_error_response(int client_fd, const char *message)
{
    char response[512];
    int length = snprintf(
        response,
        sizeof(response),
        "ERROR %s\n",
        message
    );
    if (length > 0)
        (void)send_all(client_fd, response, (size_t)length);
}

/*
 * handle_client()
 *
 * it performs the complete request/response cycle for one client.
 * The connection is intentionally kept simple. once the response has been
 * sent, main() closes the client socket. The client therefore knows that
 * the result has ended when the TCP stream reaches EOF.
 */
static void handle_client(int client_fd)
{
    char request[MAX_REQUEST];
    int request_length = receive_request(
        client_fd,
        request,
        sizeof(request)
    );
    if (request_length == -2)
    {
        send_error_response(client_fd, "Request is too long.");
        return;
    }
    if (request_length == -3)
    {
        send_error_response(client_fd, "No request received.");
        return;
    }
    if (request_length < 0)
    {
        send_error_response(client_fd, "Unable to read request.");
        return;
    }
    printf("Received request: %s\n", request);

    char command[32];
    char filename[MAX_FILENAME + 1];
    char character = '\0';
    int request_type = parse_request(
        request,
        command,
        sizeof(command),
        filename,
        sizeof(filename),
        &character
    );
    if (request_type < 0)
    {
        send_error_response(
            client_fd,
            "Invalid request. Use: toUpper <file> or count <char> <file>."
        );
        return;
    }

    char *result = NULL;
    size_t result_length = 0;
    int operation_status;
    if (request_type == 1)
    {
        operation_status = perform_to_upper(
            filename,
            &result,
            &result_length
        );
    }
    else
    {
        operation_status = perform_count(
            filename,
            character,
            &result,
            &result_length
        );
    }
    if (operation_status == -1)
    {
        send_error_response(client_fd, "Unable to read input file.");
        return;
    }
    if (operation_status == -2)
    {
        send_error_response(client_fd, "Input file is too large.");
        return;
    }
    if (operation_status != 0)
    {
        send_error_response(client_fd, "Unable to process request.");
        return;
    }

    /*
     * the header tells the client which required output filename to use.
     * the actual service result follows immediately after the newline.
     */
    const char *header = (request_type == 1)
        ? "RESULT fileUpper.txt\n"
        : "RESULT fileChar.txt\n";
    if (send_all(client_fd, header, strlen(header)) != 0 ||
        send_all(client_fd, result, result_length) != 0)
    {
        fprintf(stderr, "ERROR: failed to send response to client.\n");
    }
    free(result);
}

int main(int argc, char *argv[])
{
    int server_fd;
    int port_number;
    struct sockaddr_in server_address;
    // ./server <port-number>
    if (argc != 2)
    {
        fprintf(stderr, "Usage: %s <port-number>\n", argv[0]);
        return EXIT_FAILURE;
    }
    port_number = atoi(argv[1]);
    if (port_number <= 0 || port_number > 65535)
    {
        fprintf(stderr, "ERROR: port must be between 1 and 65535.\n");
        return EXIT_FAILURE;
    }
    /*
     * SIGPIPE can terminate a process when it writes to a connection that
     * has already been closed by the peer so ignoring it lets send() report
     * the error normally so the program can handle it.
     */
    signal(SIGPIPE, SIG_IGN);
    // create an IPv4 TCP socket
    server_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (server_fd < 0)
        error_exit("ERROR opening socket");
    /*
     * allowing quick server restarts after the previous socket enters a
     * temporary state such as TIME_WAIT.
     */
    int reuse = 1;
    if (setsockopt(
            server_fd,
            SOL_SOCKET,
            SO_REUSEADDR,
            &reuse,
            sizeof(reuse)) < 0)
    {
        close(server_fd);
        error_exit("ERROR setting SO_REUSEADDR");
    }
    memset(&server_address, 0, sizeof(server_address));
    server_address.sin_family = AF_INET;
    server_address.sin_addr.s_addr = htonl(INADDR_ANY);
    server_address.sin_port = htons((uint16_t)port_number);

    /*
     * bind() associates the socket with the requested local port.
     * INADDR_ANY allows clients to reach the server through any local
     * IPv4 interface, which is useful when testing across two machines ;)
     */
    if (bind(
            server_fd,
            (struct sockaddr *)&server_address,
            sizeof(server_address)) < 0)
    {
        close(server_fd);
        error_exit("ERROR on binding");
    }

    /*
     * listen() changes the socket into a passive listening socket.
     * The backlog value controls how many pending connections can wait
     * while the server is busy accepting/handling clients.
     */
    if (listen(server_fd, 5) < 0)
    {
        close(server_fd);
        error_exit("ERROR on listen");
    }
    printf("Server listening on port %d...\n", port_number);
    /*
     * keep accepting clients until the server process is stopped.
     * client connections are handled sequentially.
     */
    while (1)
    {
        struct sockaddr_in client_address;
        socklen_t client_length = sizeof(client_address);
        int client_fd = accept(
            server_fd,
            (struct sockaddr *)&client_address,
            &client_length
        );
        if (client_fd < 0)
        {
            if (errno == EINTR)
                continue;

            perror("ERROR on accept");
            continue;
        }
        char client_ip[INET_ADDRSTRLEN];
        if (inet_ntop(
                AF_INET,
                &client_address.sin_addr,
                client_ip,
                sizeof(client_ip)) == NULL)
        {
            strncpy(client_ip, "unknown", sizeof(client_ip));
            client_ip[sizeof(client_ip) - 1] = '\0';
        }
        printf(
            "Client connected from %s:%u\n",
            client_ip,
            (unsigned)ntohs(client_address.sin_port)
        );
        handle_client(client_fd);
        close(client_fd);
        printf("Client connection closed.\n");
    }
    close(server_fd);
    return EXIT_SUCCESS;
}
