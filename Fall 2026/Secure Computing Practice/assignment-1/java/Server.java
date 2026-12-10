import java.io.*;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

/**
 * our TCP server.
 * supported client requests:
 * toUpper <filename>
 * count <character> <filename>
 *
 * and the successful responses:
 * RESULT fileUpper.txt
 * RESULT fileChar.txt
 * The result data follows the RESULT header.
 */
public class Server {
    // entry point of the server. e.g: java Server <port-number>
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java Server <port-number>");
            return;
        }
        int port;
        try {
            port = Integer.parseInt(args[0]);
            if (port < 1 || port > 65535) {
                throw new NumberFormatException();
            }
        } catch (NumberFormatException e) {
            System.err.println(
                    "ERROR: port must be between 1 and 65535.");
            return;
        }
        /*
         * ServerSocket performs the Java equivalent of the main
         * server side socket setup:
         * socket()
         * bind()
         * listen()
         * accept() is still called explicitly below.
         */
        try (ServerSocket serverSocket = new ServerSocket(port)) {
            System.out.println(
                    "Server listening on port " + port + "...");
            /*
             * keep the server running so that Client 1, Client 2,
             * and additional clients can connect sequentially.
             */
            while (true) {
                try {
                    Socket clientSocket = serverSocket.accept();
                    System.out.println(
                            "Client connected from "
                                    + clientSocket.getInetAddress().getHostAddress()
                                    + ":"
                                    + clientSocket.getPort());
                    handleClient(clientSocket);
                } catch (IOException e) {
                    System.err.println(
                            "ERROR handling client: " + e.getMessage());
                }
            }
        } catch (IOException e) {
            System.err.println(
                    "ERROR starting server: " + e.getMessage());
        }
    }

    /**
     * it handles one complete client request.
     */
    private static void handleClient(Socket clientSocket) {
        try (
                Socket socket = clientSocket;
                BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                                socket.getInputStream(),
                                StandardCharsets.UTF_8));
                BufferedOutputStream output = new BufferedOutputStream(socket.getOutputStream())) {
            /*
             * readLine() works nicely for our protocol because each
             * client request ends with a newline.
             */
            String request = reader.readLine();
            if (request == null || request.trim().isEmpty()) {
                sendError(output, "No request received.");
                return;
            }
            System.out.println("Received request: " + request);
            processRequest(request.trim(), output);
        } catch (IOException e) {
            System.err.println(
                    "ERROR communicating with client: "
                            + e.getMessage());
        }
        System.out.println("Client connection closed.");
    }

    /**
     * determines which service the client requested.
     */
    private static void processRequest(
            String request,
            OutputStream output) throws IOException {
        // split on one or more whitespace characters.
        String[] parts = request.split("\\s+");
        if (parts.length == 2 &&
                parts[0].equals("toUpper")) {
            performToUpper(parts[1], output);
            return;
        }
        if (parts.length == 3 &&
                parts[0].equals("count") &&
                parts[1].length() == 1) {
            char character = parts[1].charAt(0);
            String filename = parts[2];
            performCount(character, filename, output);
            return;
        }
        sendError(
                output,
                "Invalid request. Use: "
                        + "toUpper <file> or count <char> <file>.");
    }

    /**
     * implements toUpper <filename>. The input file is read, converted to
     * uppercase,
     * and returned to the client.
     */
    private static void performToUpper(
            String filename,
            OutputStream output) throws IOException {
        File file = new File(filename);
        if (!file.isFile()) {
            sendError(
                    output,
                    "Unable to read input file.");
            return;
        }
        StringBuilder result = new StringBuilder();
        /*
         * BufferedReader is appropriate here because it
         * operates on text files.
         */
        try (
                BufferedReader fileReader = new BufferedReader(new FileReader(file))) {
            String line;
            while ((line = fileReader.readLine()) != null) {
                result.append(line.toUpperCase());
                /*
                 * readLine() removes the newline, so add it back to
                 * preserve the file's line oriented structure.
                 */
                result.append(System.lineSeparator());
            }
        } catch (IOException e) {
            sendError(
                    output,
                    "Unable to read input file.");
            return;
        }
        sendResult(
                output,
                "fileUpper.txt",
                result.toString());
    }

    // implements count <character> <filename>
    private static void performCount(
            char target,
            String filename,
            OutputStream output) throws IOException {
        File file = new File(filename);
        if (!file.isFile()) {
            sendError(
                    output,
                    "Unable to read input file.");
            return;
        }
        long count = 0;
        try (
                BufferedReader fileReader = new BufferedReader(new FileReader(file))) {
            int current;
            while ((current = fileReader.read()) != -1) {
                if ((char) current == target) {
                    count++;
                }
            }
        } catch (IOException e) {
            sendError(
                    output,
                    "Unable to read input file.");
            return;
        }
        String result = "Character '" + target
                + "' occurs " + count
                + " times."
                + System.lineSeparator();
        sendResult(
                output,
                "fileChar.txt",
                result);
    }

    /**
     * sends a successful response.
     * Protocol:
     * RESULT <output-file>
     * <result-data>
     * obviously.
     */
    private static void sendResult(
            OutputStream output,
            String outputFilename,
            String result) throws IOException {
        String header = "RESULT " + outputFilename + "\n";
        output.write(
                header.getBytes(StandardCharsets.UTF_8));
        output.write(
                result.getBytes(StandardCharsets.UTF_8));
        output.flush();
    }

    // sends an application-level error back to the client.
    private static void sendError(
            OutputStream output,
            String message) throws IOException {
        String response = "ERROR " + message + "\n";
        output.write(
                response.getBytes(StandardCharsets.UTF_8));
        output.flush();
    }
}