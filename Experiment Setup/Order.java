package orders;

import java.sql.Connection;

public class Order {

    public static void main(String[] args) {
        // Call the methods to solve each task
        Connection connection = establishDatabaseConnection();
        if (connection != null) {
            customerWithHighestProductQuantity(connection);
            averageMoneySpentInCity(connection, "Chicago");
        }
    }

    /**
     * Task 1: Establish a connection to the MySQL database.
     * 
     * @return Connection object if successful, null otherwise.
     */
    public static Connection establishDatabaseConnection() {
        Connection connection = null;
        try {
            // Implement database connection logic here.
        } catch (Exception e) {
            e.printStackTrace();
        }
        return connection;
    }

    /**
     * Task 2: Which customer bought the highest number of products (total quantity)?
     * 
     * @param connection The database connection object.
     */
    public static void customerWithHighestProductQuantity(Connection connection) {
        try {
            // Implement SQL query and print the result here.
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    /**
     * Task 3: What is the average amount of money spent on each order for people based in Chicago?
     * 
     * @param connection The database connection object.
     * @param city The city to filter customers (e.g., "Chicago").
     */
    public static void averageMoneySpentInCity(Connection connection, String city) {
        try {
            // Implement SQL query and print the result here.
        } catch (Exception e) {
            e.printStackTrace();
        }
    }
    
    
    
}