<?php
exit();
$first_name = $_REQUEST['first_name'];
$phone = $_REQUEST['phone'];
$last_name = $_REQUEST['last_name'];
$email_address = $_REQUEST['email_address'];
$comments = $_REQUEST['comments'];

$subject = 'Form response from Saks Art';

$a = array();
$a[] = 'You have received a form response at saksart.com.';
$a[] = 'Name: ' . $first_name . ' ' . $last_name;
$a[] = 'Email: ' . $email_address;
$a[] = 'Phone: ' . $phone;
$a[] = 'Comments:';
$a[] = $comments;
$body = join("\n", $a);

mail('brosenthal@fb.com', $my_subject, $body);
echo 'Thank you for your email. ';
echo '<a href="/">Click here to return to saksart.com</a>';
?>
