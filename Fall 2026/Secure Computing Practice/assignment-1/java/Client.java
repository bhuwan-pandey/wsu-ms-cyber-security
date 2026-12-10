import java.io.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

// the TCP client. e.g: java Client <server-IP-or-hostname> <port-number>
public class Client {
    public static void main(String[] args) {
        /*
         * since java does not include the program name in args[]. hence:
         * args[0] = server IP/hostname
         * args[1] = port
         */
        if (args.length != 2) {
            System.err.println(
                    "Usage: java Client "
                            + "<server-IP-address-or-hostname> "
                            + "<port-number>");
            return;
        }
        String hostname = args[0];
        int port;
        try {
            port = Integer.parseInt(args[1]);
            if (port < 1 || port > 65535) {
                throw new NumberFormatException();
            }
        } catch (NumberFormatException e) {
            System.err.println(
                    "ERROR: port must be between 1 and 65535.");
            return;
        }
        /*
         * creating Socket(hostname, port) performs hostname/IP
         * resolution and establishes the TCP connection.
         */
        try (
                Socket socket = new Socket(hostname, port);
                BufferedReader keyboard = new BufferedReader(
                        new InputStreamReader(System.in));
                BufferedWriter serverWriter = new BufferedWriter(
                        new OutputStreamWriter(
                                socket.getOutputStream(),
                                StandardCharsets.UTF_8));
                BufferedInputStream serverInput = new BufferedInputStream(
                        socket.getInputStream())) {
            System.out.println(
                    "Connected to "
                            + hostname
                            + " on port "
                            + port
                            + ".");
            System.out.println();
            System.out.println("Enter a request:");
            System.out.println("  toUpper <file>");
            System.out.println("  count <char> <file>");
            System.out.print("> ");
            String request = keyboard.readLine();
            if (!validateRequest(request)) {
                System.err.println(
                        "Invalid request. Use: "
                                + "toUpper <file> or "
                                + "count <char> <file>.");
                return;
            }
            /*
             * write() sends the application request.
             * newLine() provides the request delimiter expected
             * by the server's readLine().
             */
            serverWriter.write(request);
            serverWriter.newLine();
            serverWriter.flush();
            receiveResponse(serverInput);
        } catch (IOException e) {
            System.err.println(
                    "ERROR: " + e.getMessage());
        }
    }

    // chcks request syntax before sending it while the server still validates
    // requests independently.
    private static boolean validateRequest(String request) {
        if (request == null) {
            return false;
        }
        request = request.trim();
        if (request.isEmpty()) {
            return false;
        }
        String[] parts = request.split("\\s+");
        // toUpper requires command + filename
        if (parts.length == 2 &&
                parts[0].equals("toUpper")) {
            return true;
        }
        // count requires command + one character + filename
        return parts.length == 3
                && parts[0].equals("count")
                && parts[1].length() == 1;
    }

    /**
     * it receives the server response.
     * first line:
     * RESULT fileUpper.txt
     * or:
     * ERROR <message>
     * everything after a RESULT header is written to the
     * output file named by the server.
     */
    private static void receiveResponse(
            InputStream serverInput) throws IOException {
        String header = readLine(serverInput);
        if (header == null) {
            System.err.println(
                    "ERROR: server closed connection "
                            + "without a response.");
            return;
        }
        if (header.startsWith("ERROR ")) {
            System.out.println(
                    "Server: " + header.substring(6));
            return;
        }
        if (!header.startsWith("RESULT ")) {
            System.err.println(
                    "ERROR: invalid response from server.");
            return;
        }
        String outputFilename = header.substring(7).trim();
        if (!outputFilename.equals("fileUpper.txt") &&
                !outputFilename.equals("fileChar.txt")) {
            System.err.println(
                    "ERROR: server supplied an invalid output filename.");
            return;
        }
        try (
                BufferedOutputStream fileOutput = new BufferedOutputStream(
                        new FileOutputStream(outputFilename))) {
            byte[] buffer = new byte[4096];
            int bytesRead;
            /*
             * the server closes the client connection after sending
             * one response. so EOF marks the end of the
             * response body.
             */
            while ((bytesRead = serverInput.read(buffer)) != -1) {
                fileOutput.write(
                        buffer,
                        0,
                        bytesRead);
            }
        }
        System.out.println(
                "Result received successfully and stored in "
                        + outputFilename
                        + ".");
    }

    /**
     * reads one UTF-8 protocol line without wrapping the stream
     * in another buffered reader.
     */
    private static String readLine(
            InputStream input) throws IOException {
        ByteArrayOutputStream line = new ByteArrayOutputStream();
        int current;
        while ((current = input.read()) != -1) {
            if (current == '\n') {
                break;
            }
            if (current != '\r') {
                line.write(current);
            }
        }
        if (current == -1 && line.size() == 0) {
            return null;
        }
        return line.toString(
                StandardCharsets.UTF_8.name());
    }
}