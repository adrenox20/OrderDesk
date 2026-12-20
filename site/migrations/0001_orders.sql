CREATE TABLE `orders` (
	`id` text PRIMARY KEY NOT NULL,
	`customer` text NOT NULL,
	`payload` text NOT NULL
);
--> statement-breakpoint
CREATE TABLE `returns` (
	`id` text PRIMARY KEY NOT NULL,
	`customer` text NOT NULL,
	`order_id` text NOT NULL,
	`item` text NOT NULL,
	`created` integer NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `one_return` ON `returns` (`customer`,`order_id`,`item`);--> statement-breakpoint
CREATE TABLE `sessions` (
	`id` text PRIMARY KEY NOT NULL,
	`customer` text NOT NULL,
	`context` text NOT NULL,
	`expires` integer NOT NULL,
	`token` text,
	`pending` text,
	`deadline` integer
);
