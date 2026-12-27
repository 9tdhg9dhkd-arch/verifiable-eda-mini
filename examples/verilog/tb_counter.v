`timescale 1ns/1ps
module tb_counter;
    reg clk = 0;
    reg rst_n = 0;
    reg en = 0;
    wire [3:0] count;

    counter #(.WIDTH(4)) dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .count(count)
    );

    always #5 clk = ~clk;

    initial begin
        // Check reset
        #12;
        if (count !== 4'd0) begin
            $display("FAIL: reset count=%0d expected=0", count);
            $finish;
        end
        rst_n = 1;
        en = 1;
        // Count 5 cycles
        repeat (5) @(posedge clk);
        #1;
        if (count !== 4'd5) begin
            $display("FAIL: after 5 cycles count=%0d expected=5", count);
            $finish;
        end
        // Disable and hold
        en = 0;
        repeat (3) @(posedge clk);
        #1;
        if (count !== 4'd5) begin
            $display("FAIL: hold count=%0d expected=5", count);
            $finish;
        end
        $display("PASS: counter testbench succeeded");
        $finish;
    end
endmodule
