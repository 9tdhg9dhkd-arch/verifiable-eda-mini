`timescale 1ns/1ps
module tb_fsm_1011;
    reg clk = 0;
    reg rst_n = 0;
    reg din = 0;
    wire detected;
    integer hits = 0;

    fsm_1011 dut (.clk(clk), .rst_n(rst_n), .din(din), .detected(detected));
    always #5 clk = ~clk;

    task send_bit(input b);
        begin
            din = b;
            @(posedge clk);
            #1;
            if (detected) hits = hits + 1;
        end
    endtask

    initial begin
        #12 rst_n = 1;
        // Sequence: 1 0 1 1 0 1 1 -> should detect twice (overlapping)
        send_bit(1); send_bit(0); send_bit(1); send_bit(1);
        send_bit(0); send_bit(1); send_bit(1);
        if (hits !== 2) begin
            $display("FAIL: expected 2 detections, got %0d", hits);
        end else begin
            $display("PASS: fsm_1011 detected=%0d", hits);
        end
        $finish;
    end
endmodule
